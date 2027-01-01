/* Internal, flat feet only. Targets are in radians before servo feedback.
 * Timers and feedback are advanced by zero_behavior_step, never by a host. */
typedef struct {
    double bow_shift, bow_neck, bow_head;
    double hop_depth, hop_extend, hop_push, hop_tuck, hop_shift, hop_head;
    double transfer, lift, lean, roll_feedback, roll_rate, nod, hip;
    double left_spin, right_spin, left_brake, right_brake;
    double reverse_speed, sink, skim, toe;
    double preload, lift_at, transfer_at, head_turn;
    double squat, hold, return_at, release;
    double glance, pitch_stiffness, coast, pause, ankle_feedback;
    double landing_gain, tuck_time;
    double bow_rate, bow_squat, bow_balance, hop_period, hop_reset;
    double spin_rate, spin_yaw, glide_stride;
    double glide_shift, glide_neck;
    double run_stride, run_skip;
} routine_gains;

static const routine_gains tricks = {
    .bow_shift=.49, .bow_neck=1.40, .bow_head=.58,
    .hop_depth=.88, .hop_extend=1.42, .hop_push=.125, .hop_tuck=1.35,
    .hop_shift=.055, .hop_head=0,
    .transfer=-.36, .lift=1.18, .lean=.04, .roll_feedback=.14, .roll_rate=.01,
    .nod=0, .hip=.82, .preload=.9, .lift_at=.25, .transfer_at=.12,
    .head_turn=.38, .squat=0, .hold=.08, .return_at=.50, .release=.21,
    .pause=2.08, .ankle_feedback=1.24,
    .left_spin=1.085, .right_spin=1.085, .left_brake=5.71, .right_brake=5.75,
    .reverse_speed=.085, .sink=.04, .skim=.035, .toe=-.01,
    .glance=.08, .pitch_stiffness=-.4, .coast=2.10,
    .landing_gain=1.1, .tuck_time=.09,
    .bow_rate=1.20, .bow_squat=.74, .bow_balance=1.36, .hop_period=.76, .hop_reset=.18,
    .spin_rate=1.04, .spin_yaw=.055, .glide_stride=.045,
    .glide_shift=.03, .glide_neck=.06,
    .run_stride=1.03, .run_skip=.54
};

static double ramp(double t)
{
    double x = fmin(1, fmax(0, t));
    return x*x*(3-2*x);
}

static double windowed(double t, double up, double hold, double down)
{
    return ramp(t/up) - ramp((t-up-hold)/down);
}

static int run_two_metres(zero_behavior *s, const zero_input *in, uint32_t dt_us, double *out)
{
    zero_input relative = *in;
    double x = in->x_m-s->origin_x, y = in->y_m-s->origin_y;
    double c = cos(s->origin_yaw), a = sin(s->origin_yaw);
    relative.x_m = c*x + a*y;
    relative.y_m = c*y - a*x;
    relative.yaw_rad = remainder(in->yaw_rad-s->origin_yaw, TAU);
    /* Also brake on timeout if the measured distance stalls. */
    if (s->age_us >= 9000000 && !s->sprint.braking) {
        s->sprint.braking = 1;
        s->sprint.brake_us = s->sprint.elapsed_us;
    }
    zero_output step;
    /* The routine has its own stride settings, leaving ZERO_SPRINT unchanged. */
    zero_gait gait = zero_sprint_gait;
    gait.stride *= tricks.run_stride;
    if (zero_step_gait(&s->sprint, &relative, dt_us, &step, &gait)) return -1;
    for (int j=0;j<ZERO_JOINTS;j++) out[j]=step.target[j];
    return step.finished;
}

static int routine(zero_behavior *s, const zero_input *in, double t, uint32_t dt_us, double *out)
{
    pose p = neutral(s->home);
    double dt = dt_us*1e-6;
    if (s->active == ZERO_RUNNING) return run_two_metres(s,in,dt_us,out);
    if (s->active == ZERO_BOW) {
        /* A shorter salute still leaves time to damp the return to upright. */
        double bottom = .62/tricks.bow_rate + .27;
        double bend = ramp(t*tricks.bow_rate/.62) - ramp((t-bottom)/.72);
        p.balance = tricks.bow_balance;
        p.hip += (.5*tricks.bow_squat-tricks.bow_shift)*bend;
        p.knee += tricks.bow_squat*bend;
        p.ankle += (.5*tricks.bow_squat+tricks.bow_shift)*bend;
        p.neck -= tricks.bow_neck*bend;
        p.head += tricks.bow_head*(ramp((t*tricks.bow_rate-.09)/.58) - ramp((t-bottom-.04)/.60));
        pose_targets(s->home,in,p,out);
        return t >= bottom+.72;
    }
    if (s->active == ZERO_HAPPY_HOP) {
        double u = t<tricks.hop_period ? t : t-tricks.hop_period;
        double spring = tricks.hop_depth*ramp(u/.34)
                        - (tricks.hop_depth+tricks.hop_extend)*ramp((u-.34)/tricks.hop_push)
                        + (tricks.hop_tuck+tricks.hop_extend)*ramp((u-.34-tricks.hop_push)/tricks.tuck_time)
                        - tricks.hop_tuck*ramp((u-.57)/tricks.hop_reset);
        double shift = tricks.hop_shift*windowed(u,.28,.22,.30);

        p.hip += .5*spring + shift;
        p.knee += spring;
        p.ankle += .5*spring - shift;
        p.neck += tricks.hop_head*spring;
        p.head -= tricks.hop_head*spring;
        pose_targets(s->home,in,p,out);
        return t >= tricks.hop_period+.57+tricks.hop_reset;
    }
    if (s->active == ZERO_FLAMINGO) {
        int side = t<tricks.pause ? 1 : -1;
        double u = t<tricks.pause ? t : t-tricks.pause;
        double transfer = windowed(u,.32,tricks.return_at-.32,.28);
        double lift = windowed(u-tricks.lift_at,.18,tricks.hold,tricks.release);
        double push = windowed(u-tricks.transfer_at,.14,.02,.12);
        double bend = tricks.squat*windowed(u,.18,.45,.36);
        p.hip += .5*bend;
        p.knee += bend;
        p.ankle += .5*bend;
        p.neck -= tricks.nod*transfer;
        p.head += .5*tricks.nod*transfer;
        /* Resist pitch after the raised foot returns, before switching sides. */
        p.balance = tricks.ankle_feedback + tricks.landing_gain*windowed(u-.7,.2,.52,.25);
        p.hip -= tricks.lean*transfer;
        p.ankle += tricks.lean*transfer;
        pose_targets(s->home,in,p,out);
        double roll = tricks.transfer*side*transfer - tricks.roll_feedback*in->gravity[1] - tricks.roll_rate*in->gyro[0];
        out[ZERO_L_ROLL] += 3*roll;
        out[ZERO_R_ROLL] += 3*roll;
        int j = side>0 ? ZERO_L_PITCH : ZERO_R_PITCH;
        out[j] += side*3*(tricks.hip*lift-.5*tricks.preload*push);
        out[ZERO_HEAD_YAW] -= 3*side*tricks.head_turn*transfer;
        out[j+1] += side*3*(tricks.lift*lift-tricks.preload*push);
        out[j+2] += side*3*((tricks.lift-tricks.hip)*lift-.5*tricks.preload*push);
        out[ZERO_HEAD_ROLL] += side*.65*transfer;
        return t>=tricks.pause+1.6;
    }
    pose_targets(s->home,in,p,out);
    if (s->active == ZERO_MAD_SPIN) {
        s->spin_angle += in->gyro[2]*dt*s->direction;
        double brake = s->direction>0 ? tricks.left_brake : tricks.right_brake;
        double turn = t<7.3 && s->spin_angle<brake ?
                      (s->direction>0 ? tricks.left_spin : -tricks.right_spin) : 0;
        s->turn = approach(s->turn,turn,3*dt);
        if (s->turn) {
            double twist = tricks.spin_yaw*s->turn*cos(s->phase+zero_default_gait.phase);
            drive(s,in,dt*tricks.spin_rate,out);
            out[ZERO_L_YAW] += twist;
            out[ZERO_R_YAW] -= twist;
        }
        return !s->turn && !turn;
    }
    /* Backward glide, bent support knee and a trailing toe. */
    s->speed = approach(s->speed,t<tricks.coast ? -tricks.reverse_speed : 0,.23*dt);
    if (s->speed) {
        double a = sin(s->phase+zero_default_gait.phase), strength = -s->speed/tricks.reverse_speed;
        double sweep = tricks.glide_stride*strength*cos(s->phase+zero_default_gait.phase);
        double shift = tricks.glide_shift*strength;
        drive(s,in,dt,out);
        for (int j=0;j<=ZERO_R_YAW;j+=ZERO_R_YAW) {
            int side = j==0 ? 1 : -1;
            double swing = fmax(0,side*a);
            double bend = strength*(tricks.sink-tricks.skim*swing);
            out[j+2] += -sweep + side*(1.5*bend+tricks.pitch_stiffness*in->gravity[0]*strength + shift);
            out[j+3] += side*3*bend;
            out[j+4] += sweep + side*(1.5*bend+tricks.toe*strength*swing - shift);
        }
        out[ZERO_HEAD_YAW] += tricks.glance*a*strength;
        out[ZERO_NECK_PITCH] -= tricks.glide_neck*strength;
        out[ZERO_HEAD_PITCH] += tricks.glide_neck*strength;
    }
    return s->speed==0;
}
