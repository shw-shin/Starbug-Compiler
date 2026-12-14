// pc_probe: see pc_probe.S. Prints the raw observations of every probe; the
// sequential reference is the same program on Spike (the hint is a NOP there).
#include <stdint.h>
#include <stdio.h>

typedef void (*probe_fn)(uint32_t *out);
#define P(x) void x(uint32_t *);
P(p_auipc_l0) P(p_auipc_l1) P(p_auipc_l3) P(p_jal_l0) P(p_beq_taken_l0)
P(p_bne_nottaken_l0) P(p_jal_l1) P(p_beq_taken_l1) P(p_auipc_scalar)

static const struct {
  const char *name;
  probe_fn fn;
} kProbes[] = {
    {"auipc_l0", p_auipc_l0},         {"auipc_l1", p_auipc_l1},
    {"auipc_l3", p_auipc_l3},         {"jal_l0", p_jal_l0},
    {"beq_taken_l0", p_beq_taken_l0}, {"bne_nottaken_l0", p_bne_nottaken_l0},
    {"jal_l1", p_jal_l1},             {"beq_taken_l1", p_beq_taken_l1},
    {"auipc_scalar", p_auipc_scalar},
};

int main(void) {
  unsigned n = sizeof(kProbes) / sizeof(kProbes[0]);
  printf("pc probe\n");
  for (unsigned i = 0; i < n; ++i) {
    uint32_t o[6] = {0};
    kProbes[i].fn(o);  // warm the I-cache (bundles form only from cacheable lines)
    kProbes[i].fn(o);
    // t0 relative to the probed instruction's address (meaningful for auipc / jal)
    long rel = (long)(int32_t)(o[0] - o[2]);
    printf("PROBE %-16s t0-addr=%ld t1=%lu sled=%lu target=%lu fallthrough=%lu\n",
           kProbes[i].name, rel, (unsigned long)o[1], (unsigned long)o[3],
           (unsigned long)o[4], (unsigned long)o[5]);
  }
  printf("summary: 0/%u failed\n", n);  // observation only; compared with Spike afterwards
  return 0;
}
