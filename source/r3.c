/* NV4T R3: Fusion (CGEA 1.3) network support inside the Escape cluster.
   Runs in the cluster's own CAN interrupt. No other hardware. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32;
#define NOW (*(volatile u32 *)0xFFF3C004u)          /* 1 MHz */
#define MS 1000u
struct rx { u16 chan, pad; u8 *hdr; u8 *data; u16 handle; };
struct st {
  u32 t_ign, t_gear, t_sdm, t_sdmtx, t_btn, t_rbtn, t_btx, t_press, t_map, t_req, t_hold, t_test;   /* 48 */
  u32 t_grant, t_other, t_diag, t_aleft, t_areq, t_atx;                                              /* 72 */
  u8 ign, f_ign, gear, f_gear, sport, sdm_seen, sdm_pop, sdm_run;
  u8 btn_down, rkey, rel, was_down, b0, b1, b2, btx_run;
  u8 f_map, map, baro, func, miss, flips, f_hold, f_test;
  u8 f_grant, grant, grant_new, tries, f_other, f_diag, nreq, awake;                                 /* 104 */
  u8 a_pin, a_req, a_top, a_quiet, a_st, a_pos, a_seq, a_nhold;
  u8 a_list, a_radio, a_at, a_kind; u16 a_left, pad2;                                                /* 120 */
  u8 hdr[8]; u8 inj[8]; u8 hold[4][8];                                                               /* 168 */
};
#define S ((struct st *)0x4000A7E0u)
#define BOOST_RAW (*(volatile u16 *)0x4000A7D0u)
#define BOOST_T   (*(volatile u32 *)0x4000A7D4u)
#define T_HEAD ((const u8 *)0x000D2000u)            /* audio heading, 33 bytes */
#define T_A    ((const u8 *)0x000D2028u)            /* 3x8 */
#define T_B    ((const u8 *)0x000D2040u)            /* 9x8 */
#define CAN 0xFFFC0000u
#define R8(a)  (*(volatile u8 *)(a))
#define R16(a) (*(volatile u16 *)(a))
extern u32 can_precopy(void);                       /* 15b46 */
extern void can_indicate(u32 handle);               /* 15c0e */
extern u32 irq_off(void); extern void irq_on(void); /* ac5a6 / ac5ba */
extern void set_rxdata(u8 *);
#define NOINL __attribute__((noinline))

/* age check that also retires the flag, so a wrapped clock can not revive it */
static NOINL u32 fresh(u8 *f, u32 t, u32 lim) { if (!*f) return 0; if (NOW - t < lim) return 1; *f = 0; return 0; }
static NOINL void copy8(u8 *d, const u8 *s) { u32 i; for (i = 0; i < 8; i++) { d[i] = s[i]; } }
static NOINL void zero8(u8 *d) { u32 i; for (i = 0; i < 8; i++) { *(volatile u8 *)(d + i) = 0; } }
static NOINL u32 same8(const u8 *a, const u8 *b) { u32 i; for (i = 0; i < 8; i++) if (a[i] != b[i]) return 0; return 1; }
static NOINL u32 ign_on(void) { return fresh(&S->f_ign, S->t_ign, 2000 * MS) && (S->ign == 4 || S->ign == 8); }

/* hand the cluster a message as if it had just arrived */
static NOINL void inject(struct rx *r, u32 handle, u8 *d) {
  u8 *h = r->hdr, *o = r->data; u16 k = r->handle;
  S->hdr[3] = 8;
  r->hdr = S->hdr; r->data = d; r->handle = handle; set_rxdata(d);
  if (can_precopy() == 1) can_indicate(handle);
  r->hdr = h; r->data = o; r->handle = k; set_rxdata(o);
}

/* send one request through hardware slot 39, only if the cluster is not using it */
static NOINL void ask(u32 id, u32 pid) {
  u32 mb = CAN + 39 * 16;
  if (!(R8(0x40002B70u) & 1)) return;               /* driver online */
  if (R16(0x40004198u) != 0xFFFF || (R16(mb + 128) & 0x0F00) != 0x0800) return;
  R16(0x40004198u) = 0xFFFE;                        /* owned, no callback when done */
  R16(mb + 132) = id << 2;
  R16(mb + 128) = 0x0808;
  R8(mb + 136) = 2; R8(mb + 137) = 1; R8(mb + 138) = pid; R8(mb + 139) = 0;
  R8(mb + 140) = 0; R8(mb + 141) = 0; R8(mb + 142) = 0; R8(mb + 143) = 0;
  R16(mb + 128) = 0x0C48;
}

/* ---- wheel buttons: Fusion 0x081 + 0x2A1 -> Escape 0x082 ---- */
static NOINL void buttons(struct rx *r, u32 force) {
  u32 now = NOW, send = 0, held; u8 *d = S->inj;
  if (!force && now - S->t_btx < 20 * MS) return;
  if (S->btn_down && now - S->t_btn > 3000 * MS) { S->btn_down = 0; S->rel = 3; }
  if (S->rkey && now - S->t_rbtn > 600 * MS) { S->rkey = 0; S->rel = 3; }
  zero8(d);
  if (S->btn_down) {
    u32 l = S->b0;
    d[0] = l & 0x19;
    if (l & 2) d[1] = 0x40;
    if (l & 4) d[2] = 0x40;
    d[1] |= S->b1 & 0x40; d[2] |= S->b2 & 0x40;
    send = 1;
  }
  if (S->rkey) {
    u32 k = S->rkey;
    if (k == 1) d[0] |= 0x10; else if (k == 2) d[1] |= 0x40; else if (k == 3) d[2] |= 0x40;
    else if (k == 4) d[0] |= 0x08; else d[0] |= 0x01;
    send = 1;
  }
  if (send && !S->was_down) S->t_press = now;
  S->was_down = send;
  if (send) {
    held = now - S->t_press;
    if (held >= 170 * MS && held < 350 * MS) zero8(d);
    S->rel = 3;
  } else if (S->rel) S->rel--;
  else if (!(now - S->t_btx >= 50 * MS && ign_on())) return;
  S->t_btx = now;
  inject(r, 170, d);
}

/* ---- drive mode: Fusion S (0x171) -> Escape 0x420 / 0x44E ---- */
static NOINL void sport(struct rx *r) {
  u32 now = NOW; u8 *d = S->inj;
  if (now - S->t_sdmtx < 100 * MS) return;
  if (!fresh(&S->f_gear, S->t_gear, 1000 * MS)) { S->sdm_seen = 0; S->sport = 0; return; }
  if (!ign_on()) return;
  S->t_sdmtx = now;
  if (S->sdm_pop && now - S->t_sdm >= 1800 * MS) S->sdm_pop = 0;
  zero8(d);
  d[2] = S->sdm_pop; d[3] = 3; d[4] = 1;
  if (S->sport) { d[3] = 0x0B; d[6] = 2; d[7] = 8; }
  inject(r, 36, d);
  *(u32 *)d = 0x00BFFFFFu; *(u32 *)(d + 4) = 0xFFFFFFFFu;
  inject(r, 21, d);
}

/* ---- boost ---- */
static NOINL u32 want(void) {
  if (!ign_on()) { S->tries = 0; return 0; }
  if (S->tries >= 30) return 0;
  if (fresh(&S->f_other, S->t_other, 1500 * MS)) return 0;
  if (fresh(&S->f_diag, S->t_diag, 15000 * MS)) return 0;
  if (fresh(&S->f_hold, S->t_hold, 15000 * MS)) return 0;
  return 1;
}
static NOINL void boost(void) {
  u32 now = NOW;
  if (now - S->t_req < 100 * MS) return;
  if (!ign_on() || !fresh(&S->f_grant, S->t_grant, 2500 * MS) || S->grant == 0xFF) return;
  if (fresh(&S->f_hold, S->t_hold, 15000 * MS) || fresh(&S->f_diag, S->t_diag, 15000 * MS)) return;
  S->t_req = now;
  if (S->grant_new) { S->grant_new = 0; S->flips = 0; S->miss = 0; }
  if (S->miss >= 5 && S->flips < 6) { S->func ^= 1; S->flips++; S->miss = 0; }
  if (S->miss < 20) S->miss++;
  S->nreq++;
  ask(S->func ? 0x7DF : 0x7E0, (S->f_map && (S->nreq & (S->baro ? 0xFF : 7)) == 0) ? 0x33 : 0x0B);
}
static NOINL void pcm(const u8 *d) {
  if (d[0] == 3 && d[1] == 0x41 && d[2] == 0x0B) { S->map = d[3]; S->t_map = NOW; S->f_map = 1; S->miss = 0; return; }
  if (d[0] == 3 && d[1] == 0x41 && d[2] == 0x33) { if (d[3] >= 50 && d[3] <= 110) S->baro = d[3]; S->miss = 0; return; }
  if (!(d[0] < 8 && (d[1] == 0x41 || d[1] == 0x62))) { S->f_hold = 1; S->t_hold = NOW; }
}
static NOINL void needle(void) {
  int b;
  if (!S->sport || !fresh(&S->f_gear, S->t_gear, 1000 * MS) || !ign_on()) return;
  if (!fresh(&S->f_map, S->t_map, 3000 * MS)) return;
  b = S->baro ? S->baro : 101;
  BOOST_RAW = 3081 + 10 * ((int)S->map - b);
  BOOST_T = NOW;
}

/* ---- audio page (same rules as the bridge v4.2 - v4.8) ---- */
static NOINL void aud_radio(u32 id, const u8 *d) {
  u32 k = d[0] >> 4;
  if (id == 0x2C2) {
    if (k == 1 && (d[2] == 0x67 || d[2] == 0x6F) && d[3] == 6 && (d[6] | d[7])) S->a_radio = 1;
    else if (k == 0 && d[0] >= 3 && d[1] == 0x67 && d[2] == 6 && d[3] == 0) S->a_radio = 0;
  } else if (k == 1 && d[2] == 0xB3 && d[3] == 0x17) S->a_radio = 0;
}
static NOINL void aud_title(u8 *d) {
  u32 n = d[0] & 15, at;
  if (!S->a_list) return;
  if (n == 1) {
    S->a_at = 0; S->a_kind = 0;
    if (S->a_left == 4 && d[0] == 0x21 && !(d[1] | d[2] | d[3] | d[4]) && d[5] == 1 && !(d[6] | d[7])) { d[7] = 1; S->a_kind = S->a_radio ? 2 : 1; }
    return;
  }
  at = S->a_at;
  if (at > 2 || n != at + 2 || !same8(d, T_A + 8 * at)) { S->a_list = 0; return; }
  copy8(d, T_B + 24 * S->a_kind + 8 * at);
  S->a_at = at + 1;
}
static NOINL u32 aud_from_sync(u8 *d) {             /* 1 = keep from the cluster for now */
  u32 k = d[0] >> 4, i;
  if (k == 2) {
    if (!S->a_left) return S->a_st != 0;
    S->a_left--; S->t_aleft = NOW;
    aud_title(d);
    return 0;
  }
  if (k > 1) return 0;
  if (k == 1 && d[2] == 0x76 && d[3] == 0x74 && d[6] == 1 && d[7] == 5) { S->a_req = 0; S->a_quiet = 0; }
  if (S->a_st) { i = S->a_nhold; if (i < 4) { copy8(S->hold[i], d); S->a_nhold = i + 1; } return 1; }
  S->a_left = 0;
  if (k) { u32 n = ((d[0] & 15) << 8) | d[1]; while (n >= 7) { n -= 7; S->a_left++; __asm__ volatile(""); } }
  S->a_list = k == 1 && d[2] == 0x76 && d[3] == 0x74 && d[5] == 1 && d[6] == 1 && d[7] == 2;
  S->t_aleft = NOW;
  return 0;
}
static NOINL void aud_tick(struct rx *r) {
  u32 now = NOW, i, p; u8 *d = S->inj;
  if (S->a_left && now - S->t_aleft > 1000 * MS) S->a_left = 0;
  if (S->a_req && !S->a_st && !S->a_left && now - S->t_areq >= (S->a_quiet ? 60 * MS : 250 * MS)) {
    zero8(d);
    if (S->a_pin && S->a_top) {
      d[0] = 0x10; d[1] = 33;
      for (i = 0; i < 6; i++) d[2 + i] = T_HEAD[i];
      S->a_st = 2; S->a_pos = 6; S->a_seq = 1; S->t_atx = now;
    } else { d[0] = 7; d[1] = 0x76; d[2] = 0x74; d[3] = 0x10; d[4] = 1; d[5] = 1; d[6] = 5; }
    S->a_req = 0; S->a_quiet = 1;
    inject(r, 182, d);
  } else if (S->a_st == 2 && now - S->t_atx > 300 * MS) S->a_st = 0;
  else if (S->a_st == 3 && now - S->t_atx >= 9 * MS) {
    zero8(d);
    d[0] = 0x20 | (S->a_seq & 15); S->a_seq++;
    p = S->a_pos;
    for (i = 1; i < 8; i++) { if (p < 33) { d[i] = T_HEAD[p]; p++; } }
    S->a_pos = p; S->t_atx = now;
    inject(r, 182, d);
    if (p >= 33) S->a_st = 0;
  }
  if (!S->a_st && S->a_nhold) {
    u32 n = S->a_nhold; S->a_nhold = 0;
    for (i = 0; i < n; i++) { copy8(d, S->hold[i]); if (!aud_from_sync(d)) inject(r, 182, d); }
  }
}

/* every standard message on the car's bus comes through here. Returns the ID to look up. */
u32 rx_c(u32 id, struct rx *r) {
  u8 *d = r->data; u32 now = NOW, k;
  if (id == 0x3B3) { S->ign = d[0] >> 4; S->t_ign = now; S->f_ign = 1; }
  else if (id == 0x171) {
    k = d[1] >> 5; S->t_gear = now; S->f_gear = 1; S->gear = k; k = (k == 4);
    if (!S->sdm_seen) { S->sdm_seen = 1; S->sport = k; S->sdm_pop = 0; }
    else if (k != S->sport) { S->sport = k; S->t_sdm = now; S->sdm_pop = 1; }
  } else if (id == 0x081) {
    if (d[0] | d[1] | d[2]) {
      k = !S->btn_down || S->b0 != d[0] || S->b1 != d[1] || S->b2 != d[2];
      S->b0 = d[0]; S->b1 = d[1]; S->b2 = d[2]; S->t_btn = now; S->btn_down = 1;
      if (k) buttons(r, 1);
    } else if (S->btn_down) { S->btn_down = 0; S->rel = 3; buttons(r, 1); }
    id = 0x7FF;                                     /* delivered as 0x082 instead */
  } else if (id == 0x2A1) {
    k = (d[0] >= 0x28 && d[0] <= 0x2C) ? d[0] - 0x27 : 0;
    if (k) { u32 c = S->rkey != k; S->rkey = k; S->t_rbtn = now; if (c) buttons(r, 1); }
    else if (S->rkey) { S->rkey = 0; S->rel = 3; buttons(r, 1); }
  } else if (id == 0x43E) needle();
  else if (id == 0x7E8) pcm(d);
  else if (id == 0x2C2) aud_radio(id, d);
  else if (id == 0x2B7) { aud_radio(id, d); if (aud_from_sync(d)) id = 0x7FF; }
  else if (id == 0x7DF || (id >= 0x700 && id < 0x7E0 && !(id & 8))) {
    if (!(id == 0x720 && d[0] == 3 && d[1] == 0x22 && d[2] == 0xF4 && d[3] == 0x7F)) { S->f_diag = 1; S->t_diag = now; }
  } else if (id == 0x7E0) {
    if (!(d[0] < 8 && (d[1] == 0x01 || d[1] == 0x22))) { S->f_hold = 1; S->t_hold = now; }
  }
  buttons(r, 0);
  sport(r);
  boost();
  aud_tick(r);
  return id;
}

/* network management messages (0x580 - 0x5FF) take their own path */
void nm_c(struct rx *r) {
  u8 *d = r->data; u32 id = (*(u16 *)(r->hdr + 4) >> 2) & 0x7FF;
  if (id == 0x59E) {
    u32 g = d[4];
    if (g != S->grant && g != 0xFF) S->grant_new = 1;
    if (g == 0x91) S->tries = 0;
    S->grant = g; S->t_grant = NOW; S->f_grant = 1;
  } else if (d[0] == (id & 0xFF) && d[4] == d[0]) { S->f_other = 1; S->t_other = NOW; }
}

/* the cluster's own messages, already in the send slot but not released yet */
void tx_c(u32 mb, u32 h) {
  volatile u8 *b = (volatile u8 *)(mb + 136);
  if (h == 21) {                                    /* 0x591: ask for the gateway's ticket */
    if (b[0] == 0x91 && b[4] == 0xFF && want()) { b[4] = 0x91; if (S->grant != 0x91) S->tries++; }
  } else if (h == 31) {                             /* 0x30A: front parking aid enabled, as a Fusion cluster */
    if (!(b[0] & 0x30) && ign_on()) b[0] |= 0x10;
  } else if (h == 40) {                             /* 0x195: audio page request to SYNC */
    u32 q = b[4];
    if (!(q >> 6)) return;
    S->a_req = (q >> 6) == 1 && b[5] == 5;
    if (!S->a_req) return;
    if ((q & 0x3F) == 6) S->a_pin = 1;
    S->a_top = !(b[0] | b[1] | b[2] | b[3] | b[6]) && b[7] <= 1;
    S->t_areq = NOW;
  } else if (h == 11 && S->a_st == 2) {             /* 0x2BF: flow control for our heading */
    if (b[0] == 0x30) S->a_st = 3; else if (b[0] != 0x31) S->a_st = 0;
    S->t_atx = NOW;
  }
}
