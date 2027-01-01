#include <math.h>
#include "behavior.h"
#include "poses.h"

#define TAU 6.28318530717958647692
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))

typedef struct { double duration; pose target; } key_pose;
#include "motions.h"

static double bound(double x, double a)
{
    return x < -a ? -a : x > a ? a : x;
}

#include "landing.h"

static const double retry_wait[2] = {.54, .50};
static const double supine_retry_wait = .16;

static double approach(double value, double target, double delta)
{
    return value + bound(target - value, delta);
}

int zero_behavior_reset(zero_behavior *s, const double *home, int wheels)
{
    if (!s || !home || (wheels != 0 && wheels != 1)) return -1;
    zero_behavior next = {0};
    next.wheels = wheels;
    for (int i = 0; i < ZERO_JOINTS; i++) {
        if (!isfinite(home[i])) return -1;
        next.home[i] = home[i];
    }
    *s = next;
    return 0;
}

/* The final segment always returns to the platform's calibrated standing pose. */
static pose play(const zero_behavior *s, const key_pose *keys, int count,
                 double t, int *done)
{
    pose last = neutral(s->home);
    if (s->active == ZERO_GET_UP) last.balance = 0;
    for (int i = 0; i < count; ++i) {
        pose next = i == count-1 ? neutral(s->home) : keys[i].target;
        uint32_t duration = (uint32_t)(keys[i].duration * 1000000 + .5);
        if (t < duration) return blend(last, next, t / duration);
        t -= duration;
        last = next;
    }
    *done = 1;
    return last;
}

/* Continuous drive, no distance goal. The phase persists across stick changes. */
typedef struct {
    double lift, stride, lead, bias, offset, sway_s, sway_c, roll;
    double yaw, side_yaw, damping, lateral_c, lateral_s;
} drive_gains;

static const drive_gains forward = {0.321025, 0.065626, -0.034804, 0.06701, -0.020283, 0.068987, -0.010813, 1.128233, 0.082918, -0.061158, 0.003759, -0.038073, 0.031286};
static const drive_gains reverse = {0.279389, 0.097696, -0.081611, 0.051142, -0.002982, -0.004339, 0.034839, 0.950452, 0.078246, -0.070648, 0.00802, -0.154654, 0.074922};
static const drive_gains sideways = {0.285009, 0.064252, -0.014406, 0.046908, -0.015441, -0.038899, 0.010407, 1.209682, 0.126881, 0.039033, 0.018569, -0.028031, 0.024946};
static const drive_gains turning = {0.27648, 0.073929, -0.062779, -0.007179, -0.003298, 0.047061, 0.031097, 1.082845, 0.162464, -0.045834, 0.023105, -0.146955, 0.06537};

static void drive(zero_behavior *s, const zero_input *in, double dt, double *out)
{
    const zero_gait *g = &zero_default_gait;
    double u = bound(s->speed / .135, 1.45);
    double lat = bound(s->lateral / .08, 1);
    double turn = bound(s->turn / 1.5, 1);
    const drive_gains *k = fabs(turn) > fabs(u) + fabs(lat) ? &turning :
                           fabs(lat) > fabs(u) ? &sideways : u < 0 ? &reverse : &forward;
    double amount = fmin(1, fabs(u) + fabs(lat) + fabs(turn));
    double a = sin(s->phase + g->phase), b = cos(s->phase + g->phase);
    double pitch = in->gravity[0], roll = -in->gravity[1];
    for (int j = 0; j <= ZERO_R_YAW; j += ZERO_R_YAW) {
        int side = j == 0 ? 1 : -1;
        double bend = amount * k->lift * fmax(0, side * a);
        double sweep = u * (side * (k->stride * b + k->lead * a) + k->bias) + amount*k->offset;
        double tilt = amount * (k->sway_s*a + k->sway_c*b + k->roll*roll + g->roll_d*in->gyro[0]);
        double gain = 1 + g->gain;
        out[j] += gain * (side * (k->yaw*turn + k->side_yaw*lat) * b - k->damping*in->gyro[2]*amount);
        out[j+1] += gain * (tilt + side * lat * (k->lateral_c * b + k->lateral_s * a));
        out[j+2] += side * (gain * (.5*bend + sweep) + amount * g->hip_p*pitch);
        out[j+3] += side * gain * bend;
        out[j+4] += side * gain * (.5*bend - sweep);
    }
    s->phase = fmod(s->phase + TAU * g->hz * dt, TAU);
}

/* All propulsion comes from the hips. The blades have four passive joints. */
typedef struct {
    double hz, toe_c, toe_s, toe, twist_s, twist_c, twist;
    double spread, sweep, push_s, push_c, lean;
} skate_gains;

static const skate_gains swizzle = {1.644057, -0.240128, -0.112487, -0.172343, 0.0, 0.0, 0.0, 0.059699, 0.263869, 0.0, 0.0, 0.059576};
static const skate_gains spin = {1.8999, 0.176448, -0.216982, -0.075187, 0.088413, 0.006186, -0.041632, -0.049349, 0.153246, 0.128467, 0.116128, -0.018079};

static void skate(zero_behavior *s, double dt, double *out)
{
    const skate_gains *k = s->active == ZERO_SPIN ? &spin : &swizzle;
    double a = sin(s->phase), b = cos(s->phase);
    for (int j = 0; j <= ZERO_R_YAW; j += ZERO_R_YAW) {
        int side = j == 0 ? 1 : -1;
        out[j] += 3 * s->skating * (side * (k->toe_c*b+k->toe_s*a+k->toe) + s->turn * (k->twist_s*a+k->twist_c*b+k->twist));
        out[j+1] += 3 * s->skating * side * (k->spread + k->sweep * a);
        double push = 3*s->skating * (s->turn * (k->push_s*a+k->push_c*b) + side*k->lean);
        out[j+2] += push;
        out[j+4] -= push;
    }
    s->phase = fmod(s->phase + TAU * k->hz * dt, TAU);
}

typedef struct {
    double duration, hip, hip2, knee, knee2, ankle, ankle2;
    double stance_hip, stance_hip2, stance_ankle, stance_ankle2, shift;
} strike;

static const strike ball_kick = {
    .345216, .049175, .018431, -.472803, .597477, -.554272, -.230446,
    -.051871, .033801, .072312, -.013361, .1066
};
static const strike object_kick = {
    0.338531, 0.023216, 0.016751, -0.615412, 0.551826, -0.580525, -0.605909,
    -0.048489, 0.059584, -0.066887, -0.020274, 0.190762
};

static void kick(int action, double t, double *out)
{
    const strike *k = action == ZERO_STRIKE_L ? &object_kick : &ball_kick;
    if (t >= k->duration) return;
    int side = action == ZERO_KICK_R ? -1 : 1;
    int j = side > 0 ? ZERO_L_PITCH : ZERO_R_PITCH;
    int support = side < 0 ? ZERO_L_PITCH : ZERO_R_PITCH;
    double a = sin(3.141592653589793 * (t / k->duration));
    double b = sin(TAU * (t / k->duration));
    out[j] += side * 3 * (k->hip*a + k->hip2*b);
    out[j+1] += side * 3 * (k->knee*a + k->knee2*b);
    out[j+2] += side * 3 * (k->ankle*a + k->ankle2*b);
    out[support] -= side * 3 * (k->stance_hip*a + k->stance_hip2*b);
    out[support+2] -= side * 3 * (k->stance_ankle*a + k->stance_ankle2*b);
    out[j-1] += 3 * side * k->shift*a;
    out[support-1] += 3 * side * k->shift*a;
}

#include "routines.h"

static int episodic(int action)
{
    return action == ZERO_GET_UP || action == ZERO_PICK || action == ZERO_KICK_L ||
           action == ZERO_KICK_R || action == ZERO_ROLL || action == ZERO_STRIKE_L ||
           action >= ZERO_FLAMINGO;
}

int zero_behavior_step(zero_behavior *s, const zero_input *in, const zero_command *cmd,
                       uint32_t dt_us, zero_response *out)
{
    if (!s || !in || !cmd || !out || !dt_us || !isfinite(cmd->forward) ||
        !isfinite(cmd->lateral) || !isfinite(cmd->turn)) return -1;
    for (int j = 0; j < ZERO_JOINTS; ++j) if (!isfinite(in->q[j])) return -1;
    for (int j = 0; j < 3; ++j) {
        if (!isfinite(in->gyro[j]) || !isfinite(in->gravity[j])) return -1;
    }
    int action = cmd->action;
    if (action < ZERO_HOLD || action > ZERO_RUNNING) return -1;
    int roller = action == ZERO_SKATE || action == ZERO_GLIDE || action == ZERO_SPIN;
    if ((!s->wheels && roller) || (s->wheels && (action == ZERO_SEAT || action == ZERO_DRIVE ||
            (episodic(action) && action != ZERO_GET_UP)))) return -1;
    zero_behavior next = *s;
    zero_response result = {0};
    double dt = dt_us * 1e-6;
    int done = 0;
    if (!episodic(s->active)) {
        /* Only attempt a recovery at rest. A failed sequence can leave the
         * body on the opposite side, so sample gravity again before retrying. */
        int fallen = fabs(in->gravity[0]) >= .65 && in->gravity[2] > -.6;
        int quiet = fabs(in->gyro[1]) < .4 && fabs(in->gyro[0]) < .4;
        int idle = !(s->seat || s->crouch || s->speed || s->lateral || s->turn || s->skating);
        uint32_t wait_us = 500000;
        if (!s->wheels && in->gravity[0] < -.85 && s->attempts && s->attempts < 3)
            wait_us = (uint32_t)(supine_retry_wait * 1000000 + .5);
        if (!s->wheels && in->gravity[0] > .85 && s->attempts && s->attempts < 3)
            wait_us = (uint32_t)(retry_wait[s->attempts-1] * 1000000 + .5);
        next.fallen_us = fallen && quiet && idle && action == ZERO_HOLD ?
            (uint32_t)fmin(wait_us, (double)s->fallen_us + dt_us) : 0;
        int automatic = next.fallen_us >= wait_us && s->attempts < 3;
        if (automatic) action = ZERO_GET_UP;
        if (episodic(action) && (automatic || action != s->last)) {
            if (!idle) return -1;
            next.active = action;
            next.age_us = 0;
            next.face_down = in->gravity[0] > 0;
            if (action >= ZERO_FLAMINGO) {
                next.direction = cmd->turn < 0 ? -1 : 1;
                next.spin_angle = 0;
                next.phase = 0;
                if (action == ZERO_RUNNING) {
                    if (zero_reset(&next.sprint, ZERO_WALK, s->home)) return -1;
                    /* Shorten only the initial one-second standing interval. */
                    next.sprint.elapsed_us = (uint64_t)(tricks.run_skip*1000000 + .5);
                    next.origin_x = in->x_m;
                    next.origin_y = in->y_m;
                    next.origin_yaw = in->yaw_rad;
                }
            }
            if (action == ZERO_GET_UP) {
                if (!fallen) return -1;
                next.fallen_us = 0;
                next.attempts = automatic ? s->attempts + 1 : 1;
            }
            if (action != ZERO_GET_UP && in->gravity[2] > -.85) return -1;
        } else next.active = episodic(action) ? ZERO_HOLD : action;
    }
    next.last = cmd->action;
    double t = next.age_us / 1000000.0;
    double *target = result.target;
    pose stand = neutral(s->home), p = stand;
    action = next.active;
    result.active = action;
    if (action >= ZERO_FLAMINGO) {
        done = routine(&next, in, t, dt_us, target);
        if (done < 0) return -1;
        if (done) next.phase = next.turn = next.speed = 0;
    } else if (action == ZERO_GET_UP || action == ZERO_PICK || action == ZERO_ROLL) {
        const key_pose *keys;
        int count;
        if (action == ZERO_PICK) {
            keys = pick; count = COUNT(pick);
            result.jaw = t < .90 ? 1 : 0;
        } else if (action == ZERO_ROLL) {
            keys = forward_roll; count = COUNT(forward_roll);
        } else if (s->wheels) {
            keys = wheel_up; count = COUNT(wheel_up);
        } else if (next.face_down) {
            keys = prone_up; count = COUNT(prone_up);
        } else {
            keys = back_up; count = COUNT(back_up);
        }
        p = play(&next, keys, count, (double)next.age_us, &done);
        if (keys == back_up) correct_landing(&p, in, next.age_us, &done, stand);
        pose_targets(s->home, in, p, target);
    } else if (action == ZERO_KICK_L || action == ZERO_KICK_R || action == ZERO_STRIKE_L) {
        pose_targets(s->home, in, p, target);
        kick(action, t, target);
        done = t >= .50;
    } else {
        int driving = action == ZERO_DRIVE;
        int spin = action == ZERO_SPIN;
        double skate_power = spin ? 1 : action == ZERO_SKATE ? bound(cmd->forward / .30, 1) : 0;
        next.seat = approach(s->seat, action == ZERO_SEAT, dt / (action == ZERO_SEAT ? .68 : .80));
        next.crouch = approach(s->crouch, action == ZERO_CROUCH, dt / .55);
        next.speed = approach(s->speed, driving ? bound(cmd->forward, .195) : 0, .23*dt);
        next.lateral = approach(s->lateral, driving ? bound(cmd->lateral, .08) : 0, .16*dt);
        next.turn = approach(s->turn, driving || spin ? bound(cmd->turn * (driving && cmd->turn > 0 ? .90 : 1), 1.5) : 0, 3*dt);
        next.skating = approach(s->skating, skate_power, 2*dt);
        p.hip += .25 * next.crouch;
        p.ankle += .25 * next.crouch;
        p.knee += .50 * next.crouch;
        p = blend(p, seat, next.seat);
        pose_targets(s->home, in, p, target);
        if (s->wheels && next.skating) {
            if (!spin && s->active == ZERO_SPIN) next.active = ZERO_SPIN;
            skate(&next, dt, target);
        }
        else if (!s->wheels && (next.speed || next.lateral || next.turn)) drive(&next, in, dt, target);
        else next.phase = 0;
    }
    /* Unload upright ankle feedback while resting on the ground before a retry. */
    if (action == ZERO_HOLD && !next.wheels && next.attempts && fabs(in->gravity[0]) > .85)
        for (int j = 0; j < ZERO_JOINTS; ++j) target[j] = s->home[j];
    for (int j = 0; j < ZERO_JOINTS; ++j) if (!isfinite(target[j])) return -1;
    if (done) next.active = ZERO_HOLD;
    next.age_us = episodic(next.active) ? next.age_us + dt_us : 0;
    *out = result;
    *s = next;
    return 0;
}
