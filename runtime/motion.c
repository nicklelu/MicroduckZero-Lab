/* Called only by the daemon's single 50 Hz control thread. Never opens a device. */
#include "actions.h"
#include "behavior.h"
#include <math.h>
#include <string.h>

static const char *const names[] = MZ_NAMES;
static const int action[MZ_COUNT] = {ZERO_BOW, ZERO_HAPPY_HOP, ZERO_FLAMINGO,
    ZERO_MAD_SPIN, ZERO_MOONWALK, ZERO_RUNNING, 0, 0, 0, ZERO_KICK_L, ZERO_KICK_R};

int mz_action(const char *name)
{
    for (int i=0; i<MZ_COUNT; ++i) if (!strcmp(names[i],name)) return i;
    return -1;
}

typedef struct {
    zero_behavior body;
    zero_state gait;
    unsigned ticks;
    double x, y, yaw;
    int id, done;
} session;
static session current;

static int joint(int i) { return i + (i >= ZERO_R_YAW); }

/* robotd supplies its own calibrated model-frame home. No servo ID or sign
 * conversions here. The bus driver already did them. */
int mz_begin(int id, const double *home)
{
    if (id < 0 || id >= MZ_COUNT || !home) return -1;
    session next = {0};
    double base[ZERO_JOINTS];
    for (int i=0; i<ZERO_JOINTS; ++i) base[i]=home[joint(i)];
    int mode=id==MZ_SPRINT ? ZERO_SPRINT : id==MZ_WALK ? ZERO_WALK : ZERO_SQUAT;
    if (zero_behavior_reset(&next.body,base,0) || zero_reset(&next.gait,mode,base)) return -1;
    next.id=id;
    current=next;
    return 0;
}

/* Returns -1 to give control straight back, 0 for a proposal, 1 when
 * completely blended out. No partial writes on an invalid frame. */
int mz_tick(const double *q, const double *gyro, const double *gravity,
            const double *xyz, double yaw, double *stock)
{
    session *s=&current;
    zero_input in={0};
    if (!q || !gyro || !gravity || !xyz || !stock || !isfinite(yaw)) return -1;
    double norm=0;
    for (int i=0;i<3;i++) {
        if (!isfinite(gyro[i]) || !isfinite(gravity[i]) || !isfinite(xyz[i])) return -1;
        norm+=gravity[i]*gravity[i];
        in.gyro[i]=gyro[i];
        in.gravity[i]=gravity[i];
    }
    if (norm<.90 || norm>1.10 || gravity[2]>-.70) return -1;
    for (int i=0;i<15;i++) if (!isfinite(q[i]) || !isfinite(stock[i])) return -1;
    for (int i=0;i<ZERO_JOINTS;i++) in.q[i]=q[joint(i)];
    if (!s->ticks) {
        if (gravity[2]>-.965 || fabs(gyro[0])>.6 || fabs(gyro[1])>.6 || fabs(gyro[2])>.6)
            return -1;
        s->x=xyz[0]; s->y=xyz[1]; s->yaw=yaw;
    }
    double dx=xyz[0]-s->x, dy=xyz[1]-s->y;
    in.x_m=dx*cos(s->yaw)+dy*sin(s->yaw);
    in.y_m=dy*cos(s->yaw)-dx*sin(s->yaw);
    in.yaw_rad=remainder(yaw-s->yaw,6.283185307179586);
    if (!isfinite(in.x_m) || !isfinite(in.y_m) || hypot(dx,dy)>2.5) return -1;
    const int straight = s->id==MZ_WALK || s->id==MZ_SPRINT || s->id==MZ_RUN;
    if (straight && (fabs(in.y_m)>.25 || in.x_m<-.12 ||
                     (s->ticks>150 && in.x_m<.05))) return -1;
    if (++s->ticks>(s->id==MZ_WALK ? 1200u : 600u)) return -1;

    zero_output step;
    zero_response result;
    const double *target;
    int done;
    /* Pre-roll the neutral pose before starting an edge-triggered routine.
     * Blending away the first 300 ms of a spin drops its weight transfer. */
    int prepare=action[s->id] && s->ticks<=15;
    if (!action[s->id]) {
        if (zero_step(&s->gait,&in,20000,&step)) return -1;
        done=step.finished || (s->id==MZ_SQUAT && s->ticks>=270);
        target=step.target;
    } else {
        zero_command command={prepare || s->done ? ZERO_HOLD : action[s->id],0,0,0};
        if (zero_behavior_step(&s->body,&in,&command,20000,&result)) return -1;
        done=!prepare && s->body.active==ZERO_HOLD;
        target=result.target;
    }
    if (done || s->done) s->done++;
    if (s->done>=15) return 1;
    /* A normal handoff takes 300 ms. A fault always leaves stock intact. */
    double w=fmin(1.,fmin(s->ticks/15.,1.-s->done/15.));
    double next[15];
    memcpy(next,stock,sizeof next);
    for (int i=0;i<ZERO_JOINTS;i++) {
        int j=joint(i);
        if (!isfinite(target[i]) || fabs(target[i])>6.29) return -1;
        next[j]+=w*(target[i]-next[j]);
        if (!isfinite(next[j])) return -1;
    }
    memcpy(stock,next,sizeof next);
    return 0;
}
