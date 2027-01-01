#ifndef MICRODUCK_DUCKVOICE_H
#define MICRODUCK_DUCKVOICE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* One state per speaking duck. The caller owns the buffer and the
 * sample clock. No globals are mutated. */
#define DUCKVOICE_RATE 24000
typedef enum {
    DUCKVOICE_EXCITED, DUCKVOICE_CURIOUS, DUCKVOICE_SAD, DUCKVOICE_SLEEPY,
    DUCKVOICE_MOODS
} duckvoice_mood;

typedef struct {
    float x, y, c, s, gain;
} duckvoice_pole;

typedef struct {
    duckvoice_mood mood;
    uint32_t position, length, noise;
    float accent, phase, jitter, shimmer, previous;
    float hz, pitch, voice, air, burst, closure, level, flow, hiss;
    float parallel, resonance, reed, warmth;
    duckvoice_pole pole[8];
    float early[337], late[487];
} duckvoice;

/* Reference phrase "One more time!", accent from 0 to 1. Returns 0 on success. */
int duckvoice_start(duckvoice *v, duckvoice_mood mood, float accent);
/* Write up to capacity mono signed PCM samples. Returns samples written, zero
 * at end of phrase. The final block may be short. */
uint32_t duckvoice_render(duckvoice *v, int16_t *out, uint32_t capacity);

/* English text, with a fixed workspace for up to 120 ASCII characters.
 * Digits expand individually. guessed marks the start of each word spoken
 * by spelling rules. No reference to the input survives the start call. */
#define DUCKVOICE_TEXT_MAX 120
typedef struct {
    uint16_t duration;
    char phone;
    uint8_t flags;
} duckvoice_event;
typedef struct {
    duckvoice voice;
    /* "W" needs seven phones plus the following word boundary. */
    duckvoice_event events[DUCKVOICE_TEXT_MAX*8+8];
    uint8_t guessed[DUCKVOICE_TEXT_MAX];
    unsigned count, current, elapsed, word_ms, word_start, ordinal;
} duckvoice_text;

/* Returns -1 for invalid text, mood or accent. Render as for the fixed phrase. */
int duckvoice_text_start(duckvoice_text *s, const char *text, duckvoice_mood mood, float accent);
uint32_t duckvoice_text_render(duckvoice_text *s, int16_t *out, uint32_t capacity);

/* Monophonic "qua" songs. start and next are absolute PCM sample positions
 * for the current note. midi == 0 denotes a rest. Re-start to rewind. */
typedef enum {
    DUCKVOICE_TWINKLE, DUCKVOICE_JOY, DUCKVOICE_LULLABY, DUCKVOICE_ORBIT,
    DUCKVOICE_SONGS,
    /* Reserved IDs for optional songbooks outside the public catalog. */
    DUCKVOICE_STAR_WARS, DUCKVOICE_JURASSIC, DUCKVOICE_RAIDERS, DUCKVOICE_HEDWIG,
    DUCKVOICE_PIRATE, DUCKVOICE_GODFATHER, DUCKVOICE_HOBBITS, DUCKVOICE_SCHINDLER,
    DUCKVOICE_ET, DUCKVOICE_FUTURE,
    DUCKVOICE_PEPPA, DUCKVOICE_BLUEY, DUCKVOICE_PAW_PATROL,
    DUCKVOICE_PONY, DUCKVOICE_LET_IT_GO, DUCKVOICE_HAKUNA_MATATA,
    DUCKVOICE_PEPPA_HOOK, DUCKVOICE_BLUEY_HOOK, DUCKVOICE_PAW_PATROL_HOOK,
    DUCKVOICE_PONY_HOOK, DUCKVOICE_LET_IT_GO_HOOK, DUCKVOICE_SPONGEBOB,
} duckvoice_tune;
typedef struct {
    duckvoice voice;
    duckvoice_tune tune;
    uint32_t start, next, ticks;
    uint32_t section_b; /* PCM sample offset or zero for an undivided song */
    unsigned index, midi, bpm;
    float frequency, stress;
} duckvoice_song;
const char *duckvoice_song_id(duckvoice_tune tune);
int duckvoice_song_start(duckvoice_song *s, duckvoice_tune tune);
uint32_t duckvoice_song_render(duckvoice_song *s, int16_t *out, uint32_t capacity);

#ifdef __cplusplus
}
#endif
#endif
