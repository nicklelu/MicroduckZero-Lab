/* Internal, sagittally symmetric pose transitions. Angles in radians.
 * right hip, knee and ankle have reversed axes. */
#ifndef ZERO_POSES_H
#define ZERO_POSES_H
#include "zero.h"

typedef struct {
    double hip, knee, ankle, neck, head, balance;
} pose;

static pose neutral(const double *home)
{
    pose p = {home[2], home[3], home[4], home[5], home[6], 1};
    return p;
}

static pose blend(pose a, pose b, double u)
{
    double t = u < 0 ? 0 : u > 1 ? 1 : u;
    double s = t * t * (3 - 2 * t);
    pose p = {a.hip + s * (b.hip - a.hip), a.knee + s * (b.knee - a.knee),
              a.ankle + s * (b.ankle - a.ankle), a.neck + s * (b.neck - a.neck),
              a.head + s * (b.head - a.head), a.balance + s * (b.balance - a.balance)};
    return p;
}

static void pose_targets(const double *home, const zero_input *in, pose p, double *out)
{
    const double feedback = p.balance * (2 * in->gravity[0] + .20 * in->gyro[1]);
    for (int j = 0; j < ZERO_JOINTS; ++j) out[j] = 3 * home[j] - 2 * in->q[j];
    for (int j = 0; j <= ZERO_R_YAW; j += ZERO_R_YAW) {
        int side = j == ZERO_L_YAW ? 1 : -1;
        out[j+1] -= side * .106;
        out[j+2] = side * (3 * p.hip - .006) - 2 * in->q[j+2];
        out[j+3] = side * (3 * p.knee - .104) - 2 * in->q[j+3];
        out[j+4] = side * (3 * p.ankle + feedback) - 2 * in->q[j+4];
    }
    out[ZERO_NECK_PITCH] = 3 * p.neck - .031 - 2 * in->q[ZERO_NECK_PITCH];
    out[ZERO_HEAD_PITCH] = 3 * p.head - .049 - 2 * in->q[ZERO_HEAD_PITCH];
    out[ZERO_HEAD_ROLL] -= .004;
}
#endif
