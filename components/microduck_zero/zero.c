#include "zero.h"
#include <math.h>
#include <stddef.h>

#define TAU 6.28318530717958647692

/* Static torque compensation for the walking model's 0.55 servo gain. */
static const double trim[ZERO_JOINTS] = {
    0, -.106, -.006, -.104, 0, -.031, -.049, 0, -.004, 0, .106, .006, .104, 0
};

/* Original walking settings also define the unchanged turning controller. */
static const zero_gait turn_gait = {
    .hz = 2.4, .lift = .24, .sway_s = .03, .sway_c = .11, .roll_p = .6,
    .gain = 2.6, .pitch_p = 2.4, .pitch_d = .22, .hip_p = 1
};

/* Direct walk. Build support before driving forward and shorten the stride
 * before reducing lift on the final steps. Turns use their original gains. */
const zero_gait zero_default_gait = {
    .hz = 2.9627, .lift = .2873, .stride = .0977, .lead = -.0582, .bias = .0476,
    .sway_s = -.015, .sway_c = .0406, .roll_p = .9601, .roll_d = -.0161,
    .steer = .3831, .track = 2.595, .yaw_p = .1376, .yaw_d = .0153, .steer_phase = .2228,
    .gain = 3.0806, .pitch_p = 2.1356, .pitch_d = .2478, .hip_p = .9649,
    .phase = -.5973, .delay = .8015, .boost = -.28,
    .brake = .39, .settle = .72, .stop_bias = -.02
};

/* Flat sprint with a short flight phase. Keep braking separate from the walk. */
const zero_gait zero_sprint_gait = {
    .hz = 3.79376, .lift = 0.50973, .stride = 0.15869, .lead = -0.1603,
    .bias = 0.08583, .sway_s = -0.058, .sway_c = -0.01344, .roll_p = 1.00904,
    .roll_d = -0.02479, .steer = 0.18685, .track = 2.17934, .yaw_p = -0.0629,
    .yaw_d = 0.0052, .steer_phase = 0.31912, .gain = 3.20735, .pitch_p = 1.1267,
    .pitch_d = 0.27274, .hip_p = -0.4062, .phase = -0.3139, .delay = 0.46129,
    .boost = -0.64323, .brake = 0.32004, .settle = 0.78479, .stop_bias = 0.02275,
    .spring_s = 0.15122, .spring_c = 0.01316, .approach = 0.27561, .slow = 0.67959,
    .plant = 0.38333, .lean_limit = 0.0, .ankle_catch = 0.0, .hip_catch = 0.0,
    .lift_taper = 0.04519, .pitch_brake = 0.3992, .hip_brake = 2.86648, .spring_brake = 0.33656,
    .yaw_limit = 0.144, .yaw_extra = -1.05
};

static double clamp(double x, double lo, double hi)
{
    return x < lo ? lo : (x > hi ? hi : x);
}

static int valid(const double *values, size_t count)
{
    for (size_t i = 0; i < count; ++i) {
        if (!isfinite(values[i])) return 0;
    }
    return 1;
}

int zero_reset(zero_state *state, int32_t mode, const double home[ZERO_JOINTS])
{
    if (!state || !home || mode < ZERO_STAND || mode > ZERO_SPRINT ||
        !valid(home, ZERO_JOINTS)) return -1;
    zero_state initial = {0};
    initial.mode = mode;
    for (int j = 0; j < ZERO_JOINTS; ++j) initial.home[j] = home[j];
    *state = initial;
    return 0;
}

static void control(const zero_state *state, const zero_input *in, double t,
                    double move, int turn, const zero_gait *g, double *target)
{
    const int stepping = state->mode == ZERO_WALK || state->mode == ZERO_SPRINT || turn != 0;
    const double pitch = in->gravity[0], roll = -in->gravity[1];
    /* Change the steering slope only for sustained heading errors. */
    const double outside = state->yaw_avg - clamp(state->yaw_avg, -g->yaw_limit, g->yaw_limit);
    const double steer = turn ? -.07 * turn :
        clamp(g->steer * (state->yaw_avg + g->track * in->y_m) + g->yaw_extra * outside, -.22, .22);
    const double squat = state->mode == ZERO_SQUAT ?
        clamp(fmin(t - 1, 4 - t), 0, 1) : 0;
    const double phase = TAU * (stepping ? g->hz : 2.0) * (t - 1) + (stepping ? g->phase : 0);
    const double s = move ? move * sin(phase) : 0;
    const double c = move ? move * cos(phase) : 0;

    /* Establish support before extending the stride. */
    const double start = g->delay > 0 ? clamp((t - 1 - g->delay) / .56, 0, 1) : 1;
    /* Blend in the stopping gains as the stride shortens. Full-speed strides
     * retain their original lift, pitch response and double-frequency push. */
    const double remaining = g->approach > 0 ? clamp((2 - in->x_m) / g->approach, 0, 1) : 1;
    const double approach = g->approach > 0 ? g->slow + (1 - g->slow) * remaining : 1;
    const double decel = 1 - remaining;
    const double drive = start * approach;
    /* Keep alternating support as the feet return under the body. */
    const double coast = state->braking && g->brake > 0 ?
        clamp(1 - (t - state->brake_us / 1000000.0) / g->brake, 0, 1) : 1;
    const double lift = 1 + g->boost * (1 - start) - g->lift_taper * decel;
    /* Both legs extend together at toe-off. Use double-angle identities
     * so the controller does not need another pair of trig calls. */
    const double spring = drive * coast * (2 * g->spring_s * s * c + g->spring_c * (c * c - s * s)) *
                          (1 - g->spring_brake * decel);
    for (int j = 0; j < ZERO_JOINTS; ++j) target[j] = state->home[j];
    for (int side = 1; side >= -1; side -= 2) {
        const int j = side == 1 ? ZERO_L_YAW : ZERO_R_YAW;
        double bend, sweep;
        if (stepping) {
            /* Shift weight toward the supporting leg and flex the other knee. */
            bend = g->lift * lift * fmax(0, side * s) + spring;
            sweep = turn ? 0 : drive * coast * side * (g->stride * c + g->lead * s) + g->bias * move;
            sweep -= g->plant * move * (1 - approach);
            if (state->braking) sweep += g->stop_bias * move * (1 - coast);
            target[j] -= side * steer * (c + g->steer_phase * s);
            /* Both hip yaw axes react against trunk rotation. */
            target[j] -= move * (g->yaw_p * in->yaw_rad + g->yaw_d * in->gyro[2]);
            target[j + 1] += g->sway_s * s + g->sway_c * c + g->roll_p * roll
                             + g->roll_d * in->gyro[0];
        } else {
            /* Stand and squat have zero move. Only the initial gait shuffles. */
            bend = (move ? .24 * fmax(0, side * sin(phase)) * move : 0) + .50 * squat;
            sweep = move ? side * .14 * cos(phase) * move : 0;
        }
        target[j + 2] += side * (.5 * bend + sweep);
        target[j + 3] += side * bend;
        target[j + 4] += side * (.5 * bend - sweep);
    }

    const double gain = stepping ? g->gain : 2.0;
    for (int j = 0; j < ZERO_JOINTS; ++j) {
        target[j] = target[j] + trim[j] + gain * (target[j] - in->q[j]);
    }
    /* Continuous disturbance response, with mirrored pitch axes. */
    const double balance = stepping ? (g->pitch_p + g->pitch_brake * decel) * pitch + g->pitch_d * in->gyro[1]
                                    : 2 * pitch + .20 * in->gyro[1];
    target[ZERO_L_ANKLE] += balance;
    target[ZERO_R_ANKLE] -= balance;
    if (stepping) {
        target[ZERO_L_PITCH] += (g->hip_p + g->hip_brake * decel) * pitch;
        target[ZERO_R_PITCH] -= (g->hip_p + g->hip_brake * decel) * pitch;
        if (g->lean_limit > 0 && pitch > g->lean_limit) {
            const double excess = pitch - g->lean_limit;
            target[ZERO_L_ANKLE] += g->ankle_catch * excess;
            target[ZERO_R_ANKLE] -= g->ankle_catch * excess;
            target[ZERO_L_PITCH] += g->hip_catch * excess;
            target[ZERO_R_PITCH] -= g->hip_catch * excess;
        }
    }
}

int zero_step(zero_state *state, const zero_input *in, uint32_t dt_us, zero_output *out)
{
    return zero_step_gait(state, in, dt_us, out, &zero_default_gait);
}

int zero_step_gait(zero_state *state, const zero_input *in, uint32_t dt_us,
                   zero_output *out, const zero_gait *gait)
{
    if (!state || !in || !out || !gait || !dt_us || state->elapsed_us > UINT64_MAX - dt_us ||
        !valid(in->q, ZERO_JOINTS) || !valid(in->gyro, 3) || !valid(in->gravity, 3) ||
        !isfinite(in->x_m) || !isfinite(in->y_m) || !isfinite(in->yaw_rad)) return -1;

    zero_state next = *state;
    zero_output result;
    const int turn = (state->mode == ZERO_LEFT) - (state->mode == ZERO_RIGHT);
    const int straight = state->mode == ZERO_WALK || state->mode == ZERO_SPRINT;
    const int walking = straight || state->mode == ZERO_INITIAL_WALK;
    if (state->mode == ZERO_SPRINT) gait = &zero_sprint_gait;
    const double t = state->elapsed_us / 1000000.0;
    if (state->last_dt_us) {
        /* This measurement follows the PREVIOUS interval. dt_us describes
         * the upcoming one, so it must not change the current target. */
        const double alpha = state->last_dt_us == 20000 ? .08 :
            1 - pow(.92, state->last_dt_us / 20000.0);
        next.yaw_avg += alpha * (in->yaw_rad - next.yaw_avg);
    }
    if (!state->braking && ((turn && turn * next.yaw_avg >= 1.42) ||
                            (walking && in->x_m >= 2.0))) {
        next.braking = 1;
        next.brake_us = state->elapsed_us;
    }
    double move = (walking || turn) ? clamp((t - 1) / .6, 0, 1) : 0;
    if (next.braking) {
        const double stop = next.brake_us / 1000000.0;
        const double duration = straight && gait->settle > 0 ? gait->settle : .6;
        move *= clamp(1 - (t - stop) / duration, 0, 1);
    }
    control(&next, in, t, move, turn, turn ? &turn_gait : gait, result.target);
    if (!valid(result.target, ZERO_JOINTS)) return -1;
    result.finished = next.braking && state->elapsed_us - next.brake_us >= 2000000;
    next.elapsed_us += dt_us;
    next.last_dt_us = dt_us;
    *state = next;
    *out = result;
    return 0;
}
