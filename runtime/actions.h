/* The wire order is part of the v1 protocol. The bidirectional indices skip
 * robotd's mouth at 9. Stock robotd always owns that extra joint. */
#ifndef MZ_ACTIONS_H
#define MZ_ACTIONS_H
#define MZ_VERSION "0.1.0-preview.2"
#define MZ_SOCKET "/run/robotd/microduck-zero-v1.sock"
#define MZ_NAMES {"bow","happy-hop","flamingo","mad-spin","moonwalk","running", \
                  "sprint","walk","squat","kick-left","kick-right"}
enum { MZ_BOW, MZ_HOP, MZ_FLAMINGO, MZ_SPIN, MZ_MOON, MZ_RUN, MZ_SPRINT,
       MZ_WALK, MZ_SQUAT, MZ_KICK_L, MZ_KICK_R, MZ_COUNT };
#endif
