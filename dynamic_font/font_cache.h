#ifndef FONT_CACHE_H
#define FONT_CACHE_H

#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/*
 * 128-bit packed key for single-glyph cache lookup.
 * Designed to fit within two 64-bit registers to eliminate Python heap allocation.
 */
typedef struct {
    uint32_t codepoint;           /* Unicode codepoint (0 to 0x10FFFF) */
    uint16_t size;                /* Rendered pixel size */
    uint16_t face_id;             /* Compact 16-bit identifier for font face */
    uint32_t color_rgba;          /* 32-bit packed color (0xRRGGBBAA) */
    int16_t  emoji_offset_fixed;  /* Fixed-point representation: (int16_t)(EMOJI_OFFSET_Y * 1000) */
    uint8_t  flags;               /* Bit 0: aa, Bit 1: smooth, Bit 2: modern */
    uint8_t  pad;                 /* Explicit byte alignment padding */
} GlyphKey;

/*
 * Node structure for the combined Hash Map and Doubly-Linked LRU List.
 */
typedef struct GlyphNode {
    GlyphKey key;
    void* value;                  /* Holds PyObject* pointing to pygame.Surface */
    int advance;                  /* Horizontal pen advance step */
    struct GlyphNode* prev;       /* Preceding node in LRU list */
    struct GlyphNode* next;       /* Following node in LRU list */
    struct GlyphNode* hnext;      /* Hash collision bucket chain */
} GlyphNode;

/*
 * High-performance O(1) LRU Cache container.
 */
typedef struct {
    GlyphNode** buckets;          /* Hash table bucket array */
    GlyphNode* head;              /* MRU (Most Recently Used) sentinel/head */
    GlyphNode* tail;              /* LRU (Least Recently Used) tail */
    size_t capacity;              /* Maximum allowed entries */
    size_t count;                 /* Current number of entries */
    size_t bucket_mask;           /* Bitmask for fast modulo indexing */
} FastLRU;

/*
 * Allocates and initializes a new FastLRU cache.
 * Bucket count is automatically rounded up to the nearest power of two.
 */
FastLRU* lru_create(size_t capacity);

/*
 * Destroys the cache and releases all allocated memory.
 * Invokes free_val_cb on each stored value (e.g. Py_DECREF).
 */
void lru_destroy(FastLRU* cache, void (*free_val_cb)(void*));

/*
 * Looks up a glyph in the cache.
 * Returns the stored pointer (PyObject*) on hit and promotes the node to MRU;
 * returns NULL on cache miss.
 */
void* lru_get(FastLRU* cache, const GlyphKey* key, int* out_adv);

/*
 * Inserts or updates an entry in the cache.
 * If the key already exists, returns the previous value pointer for cleanup.
 * If capacity is exceeded, evicts the LRU tail and writes its pointer to *out_evicted.
 */
void* lru_put(FastLRU* cache, const GlyphKey* key, void* value, int advance, void** out_evicted);

/*
 * Clears all entries from the cache while keeping the container intact.
 */
void lru_clear(FastLRU* cache, void (*free_val_cb)(void*));

#ifdef __cplusplus
}
#endif

#endif /* FONT_CACHE_H */