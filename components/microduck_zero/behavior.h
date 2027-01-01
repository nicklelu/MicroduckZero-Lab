#ifndef MICRODUCK_BEHAVIOR_H
#define MICRODUCK_BEHAVIOR_H
#include "zero.h"

#ifdef __cplusplus
extern "C" {
#endif

/* A command stream, one instance per duck. Keep sending the desired posture.
 * Kicks, pick, roll and the six flat-ground routines are edge-triggered. Release to HOLD before repeating.
 * Reconfigure equipment only while stopped, with matching physical attachments. */
enum {
    ZERO_HOLD, ZERO_DRIVE, ZERO_CROUCH, ZERO_SEAT, ZERO_GET_UP, ZERO_PICK,
    ZERO_KICK_L, ZERO_KICK_R, ZERO_SKATE, ZERO_GLIDE, ZERO_SPIN, ZERO_ROLL,
    ZERO_STRIKE_L, /* stronger left kick for sliding objects */
    ZERO_FLAMINGO, ZERO_HAPPY_HOP, ZERO_MAD_SPIN, ZERO_MOONWALK, ZERO_BOW,
    ZERO_RUNNING /* 2 m, requires x_m, y_m and yaw_rad from the platform */
};
typedef struct {
    int32_t action;
    double forward, lateral, turn; /* m/s, m/s, rad/s, relative to the body */
} zero_command;

typedef struct {
    double home[ZERO_JOINTS];
    double phase, speed, lateral, turn, crouch, seat, skating;
    uint64_t age_us;
    int32_t active, last, wheels, face_down;
    uint32_t fallen_us, attempts;
    double spin_angle, direction;
    zero_state sprint;
    double origin_x, origin_y, origin_yaw;
} zero_behavior;

typedef struct {
    double target[ZERO_JOINTS];
    double jaw; /* normalized opening request, routed separately by platform */
    int32_t active;
} zero_response;

int zero_behavior_reset(zero_behavior *s, const double *home, int wheels);
int zero_behavior_step(zero_behavior *s, const zero_input *in, const zero_command *cmd,
                       uint32_t dt_us, zero_response *out);
#ifdef __cplusplus
}
#endif
#endif
