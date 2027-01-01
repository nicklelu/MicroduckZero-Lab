#ifndef MICRODUCK_ZERO_H
#define MICRODUCK_ZERO_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum {
    ZERO_STAND, ZERO_SQUAT, ZERO_WALK, ZERO_LEFT, ZERO_RIGHT,
    ZERO_INITIAL_WALK, /* Retained only to measure the old shuffling gait. */
    ZERO_SPRINT        /* Flat 2 m sprint, tuned separately from ZERO_WALK. */
};

enum {
    ZERO_L_YAW, ZERO_L_ROLL, ZERO_L_PITCH, ZERO_L_KNEE, ZERO_L_ANKLE,
    ZERO_NECK_PITCH, ZERO_HEAD_PITCH, ZERO_HEAD_YAW, ZERO_HEAD_ROLL,
    ZERO_R_YAW, ZERO_R_ROLL, ZERO_R_PITCH, ZERO_R_KNEE, ZERO_R_ANKLE,
    ZERO_JOINTS
};

/* Platform measurements at the start of this interval, expressed in SI units.
 * Body axes: +X forward, +Y left, +Z up. Positions and yaw are relative to
 * the starting frame. Gravity is the unit down vector in the body frame. */
typedef struct {
    double q[ZERO_JOINTS];  /* rad */
    double gyro[3];         /* rad/s */
    double gravity[3];
    double x_m, y_m, yaw_rad;
} zero_input;

typedef struct {
    double target[ZERO_JOINTS]; /* rad, before hardware-specific limits */
    int32_t finished;           /* braking observation window is complete */
} zero_output;

/* Straight gaits. Stride and sway are sine/cosine amplitudes in radians.
 * Gains act on radians, radians per second, and lateral position in metres. */
typedef struct {
    double hz, lift, stride, lead, bias, sway_s, sway_c;
    double roll_p, roll_d, steer, track, yaw_p, yaw_d, steer_phase;
    double gain, pitch_p, pitch_d, hip_p, phase;
    double delay, boost;   /* initial stride delay (s) and fractional lift adjustment */
    double brake, settle, stop_bias; /* stride decay (s), support decay (s), hip offset (rad) */
    double spring_s, spring_c; /* symmetric knee motion at twice the stride frequency (rad) */
    double approach, slow; /* distance to start shortening strides (m), residual fraction at 2 m */
    double plant; /* advance foot placement as stride length decreases (rad) */
    double lean_limit, ankle_catch, hip_catch; /* optional gravity-X threshold and gains */
    double lift_taper, pitch_brake, hip_brake, spring_brake; /* changes over the approach */
    double yaw_limit, yaw_extra; /* filtered yaw threshold (rad), change in steering gain */
} zero_gait;

extern const zero_gait zero_default_gait;
extern const zero_gait zero_sprint_gait;

/* One instance per robot. Caller owns all storage. No global controller state. */
typedef struct {
    double home[ZERO_JOINTS];
    double yaw_avg;
    uint64_t elapsed_us, brake_us;
    int32_t mode, braking;
    uint32_t last_dt_us;
} zero_state;

/* Both functions return 0 on success, -1 for invalid arguments. On error
 * neither the state nor output is changed. Discard the output on failure.
 * Reset once per task. The first step samples at t=0 and advances by dt_us.
 * The tuned control period is 20000 us. Keep stepping to hold after braking. */
int zero_reset(zero_state *state, int32_t mode, const double home[ZERO_JOINTS]);
int zero_step(zero_state *state, const zero_input *in, uint32_t dt_us, zero_output *out);

/* Optional parameter sweep entry point. Keep the profile fixed for a trial.
 * Only ZERO_WALK accepts custom settings. ZERO_SPRINT uses its own preset. */
int zero_step_gait(zero_state *state, const zero_input *in, uint32_t dt_us,
                   zero_output *out, const zero_gait *gait);

#ifdef __cplusplus
}
#endif
#endif
