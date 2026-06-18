/*
 * TCA9548A I2C Multiplexer – Wokwi Custom Chip Implementation
 *
 * Simulates an 8-channel I2C bus multiplexer (TCA9548A / TCA9548A-compatible).
 * Upstream I2C address is 0x70 + (A2:A1:A0).
 * Writing one byte sets the channel-enable bitmask (bit N → channel N).
 * Reading one byte returns the current channel-enable bitmask.
 * RESET (active-low) clears the control register to 0x00.
 */

#include "wokwi-api.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TCA9548A_BASE_ADDR    0x70
#define TCA9548A_NUM_CHANNELS 8
#define TCA9548A_DEFAULT_CTRL 0x00

/* ---------- chip state -------------------------------------------------- */

typedef struct {
  /* upstream I2C */
  i2c_dev_t i2c_dev;

  /* pins */
  pin_t pin_sda;
  pin_t pin_scl;
  pin_t pin_int;
  pin_t pin_reset;
  pin_t pin_a0;
  pin_t pin_a1;
  pin_t pin_a2;
  pin_t pin_vcc;
  pin_t pin_gnd;

  /* downstream channel pins */
  pin_t ch_sda[TCA9548A_NUM_CHANNELS];
  pin_t ch_scl[TCA9548A_NUM_CHANNELS];

  /* internal registers */
  uint8_t control_reg;       /* channel-enable bitmask                */
  uint8_t i2c_address;       /* computed from A2:A1:A0                */
  bool    in_transaction;    /* true while an I2C transaction is open */
  bool    reset_active;      /* true while RESET is asserted (low)   */
} chip_state_t;

/* forward declarations */
static bool     on_i2c_connect(void *ctx, uint32_t address, bool read);
static uint8_t  on_i2c_read(void *ctx);
static bool     on_i2c_write(void *ctx, uint8_t data);
static void     on_i2c_disconnect(void *ctx);
static void     on_reset_pin_change(void *ctx, pin_t pin, uint32_t value);
static void     apply_channel_state(chip_state_t *state);
static uint8_t  read_i2c_address(chip_state_t *state);

/* ---------- helpers ----------------------------------------------------- */

/*
 * Compute the I2C slave address from the A0–A2 address pins.
 * Returns a 7-bit address in the range [0x70, 0x77].
 */
static uint8_t read_i2c_address(chip_state_t *state) {
  uint8_t a0 = pin_read(state->pin_a0) ? 1 : 0;
  uint8_t a1 = pin_read(state->pin_a1) ? 1 : 0;
  uint8_t a2 = pin_read(state->pin_a2) ? 1 : 0;
  return TCA9548A_BASE_ADDR | (a2 << 2) | (a1 << 1) | a0;
}

/*
 * Drive the downstream SDA/SCL channel pins to reflect the current
 * control register value.  Enabled channels mirror the upstream bus;
 * disabled channels are tri-stated (pulled high).
 */
static void apply_channel_state(chip_state_t *state) {
  for (int ch = 0; ch < TCA9548A_NUM_CHANNELS; ch++) {
    if (state->control_reg & (1 << ch)) {
      pin_mode(state->ch_sda[ch], OUTPUT);
      pin_mode(state->ch_scl[ch], OUTPUT);
    } else {
      pin_mode(state->ch_sda[ch], INPUT);
      pin_mode(state->ch_scl[ch], INPUT);
    }
  }
}

/* ---------- I2C callbacks ----------------------------------------------- */

/*
 * Called when the upstream master addresses this chip.
 * Returns true (ACK) only when the address matches and the chip is not
 * held in reset.  Any other condition returns false (NACK).
 */
static bool on_i2c_connect(void *ctx, uint32_t address, bool read) {
  chip_state_t *state = (chip_state_t *)ctx;
  if (state == NULL) {
    fprintf(stderr, "TCA9548A: on_i2c_connect called with NULL context\n");
    return false;
  }

  if (state->reset_active) {
    fprintf(stderr, "TCA9548A: NACK – chip is held in reset\n");
    return false;
  }

  uint8_t expected = read_i2c_address(state);
  if ((uint8_t)address != expected) {
    /* Not our address – do not ACK. */
    return false;
  }

  state->in_transaction = true;
  return true; /* ACK */
}

/*
 * Master reads from the chip → return the control register.
 */
static uint8_t on_i2c_read(void *ctx) {
  chip_state_t *state = (chip_state_t *)ctx;
  if (state == NULL) {
    fprintf(stderr, "TCA9548A: on_i2c_read called with NULL context\n");
    return 0xFF;
  }

  if (state->reset_active) {
    fprintf(stderr,
            "TCA9548A: read while in reset – returning default 0x%02X\n",
            TCA9548A_DEFAULT_CTRL);
    return TCA9548A_DEFAULT_CTRL;
  }

  return state->control_reg;
}

/*
 * Master writes to the chip → update the control register.
 * Returns true (ACK) on success.
 */
static bool on_i2c_write(void *ctx, uint8_t data) {
  chip_state_t *state = (chip_state_t *)ctx;
  if (state == NULL) {
    fprintf(stderr, "TCA9548A: on_i2c_write called with NULL context\n");
    return false;
  }

  if (state->reset_active) {
    fprintf(stderr, "TCA9548A: write while in reset – NACK\n");
    return false;
  }

  state->control_reg = data;
  apply_channel_state(state);
  return true; /* ACK */
}

/*
 * Called when the I2C transaction ends (STOP / repeated START to another
 * device).
 */
static void on_i2c_disconnect(void *ctx) {
  chip_state_t *state = (chip_state_t *)ctx;
  if (state == NULL) {
    fprintf(stderr, "TCA9548A: on_i2c_disconnect called with NULL context\n");
    return;
  }
  state->in_transaction = false;
}

/* ---------- RESET pin handler ------------------------------------------- */

/*
 * RESET is active-low.  When asserted, the control register is cleared to
 * 0x00 (all channels disabled) and the chip refuses I2C transactions.
 */
static void on_reset_pin_change(void *ctx, pin_t pin, uint32_t value) {
  chip_state_t *state = (chip_state_t *)ctx;
  if (state == NULL) {
    fprintf(stderr, "TCA9548A: on_reset_pin_change called with NULL context\n");
    return;
  }

  (void)pin; /* unused */

  bool reset_asserted = (value == LOW);
  if (reset_asserted && !state->reset_active) {
    /* Falling edge – enter reset */
    state->reset_active  = true;
    state->control_reg   = TCA9548A_DEFAULT_CTRL;
    state->in_transaction = false;
    apply_channel_state(state);
    fprintf(stderr, "TCA9548A: reset asserted – control register cleared\n");
  } else if (!reset_asserted && state->reset_active) {
    /* Rising edge – exit reset */
    state->reset_active = false;
    fprintf(stderr, "TCA9548A: reset released\n");
  }
}

/* ---------- chip_init --------------------------------------------------- */

void chip_init(void) {
  chip_state_t *state = calloc(1, sizeof(chip_state_t));
  if (state == NULL) {
    fprintf(stderr,
            "TCA9548A: FATAL – failed to allocate chip state (%zu bytes)\n",
            sizeof(chip_state_t));
    return;
  }

  /* ---- pins ---------------------------------------------------------- */
  state->pin_sda   = pin_init("SDA",   INPUT);
  state->pin_scl   = pin_init("SCL",   INPUT);
  state->pin_int   = pin_init("INT",   OUTPUT);
  state->pin_reset = pin_init("RESET", INPUT_PULLUP);
  state->pin_a0    = pin_init("A0",    INPUT_PULLDOWN);
  state->pin_a1    = pin_init("A1",    INPUT_PULLDOWN);
  state->pin_a2    = pin_init("A2",    INPUT_PULLDOWN);
  state->pin_vcc   = pin_init("VCC",   INPUT);
  state->pin_gnd   = pin_init("GND",   INPUT);

  /* downstream channel pins */
  const char *ch_names_sda[] = {
    "CH0-SDA", "CH1-SDA", "CH2-SDA", "CH3-SDA",
    "CH4-SDA", "CH5-SDA", "CH6-SDA", "CH7-SDA"
  };
  const char *ch_names_scl[] = {
    "CH0-SCL", "CH1-SCL", "CH2-SCL", "CH3-SCL",
    "CH4-SCL", "CH5-SCL", "CH6-SCL", "CH7-SCL"
  };
  for (int ch = 0; ch < TCA9548A_NUM_CHANNELS; ch++) {
    state->ch_sda[ch] = pin_init(ch_names_sda[ch], INPUT);
    state->ch_scl[ch] = pin_init(ch_names_scl[ch], INPUT);
  }

  /* ---- default state ------------------------------------------------- */
  state->control_reg    = TCA9548A_DEFAULT_CTRL;
  state->in_transaction = false;
  state->reset_active   = (pin_read(state->pin_reset) == LOW);

  /* INT is open-drain, default deasserted (high) */
  pin_write(state->pin_int, HIGH);

  /* ---- RESET pin watch ----------------------------------------------- */
  const pin_watch_config_t reset_watch = {
    .edge     = BOTH,
    .pin_change = on_reset_pin_change,
    .user_data  = state,
  };
  if (!pin_watch(state->pin_reset, &reset_watch)) {
    fprintf(stderr,
            "TCA9548A: WARNING – failed to register RESET pin watch; "
            "reset functionality will not work\n");
  }

  /* ---- I2C device ---------------------------------------------------- */
  state->i2c_address = read_i2c_address(state);

  const i2c_config_t i2c_cfg = {
    .user_data  = state,
    .address    = state->i2c_address,
    .scl        = state->pin_scl,
    .sda        = state->pin_sda,
    .connect    = on_i2c_connect,
    .read       = on_i2c_read,
    .write      = on_i2c_write,
    .disconnect = on_i2c_disconnect,
  };
  state->i2c_dev = i2c_init(&i2c_cfg);
  if (state->i2c_dev == 0) {
    fprintf(stderr,
            "TCA9548A: FATAL – i2c_init failed for address 0x%02X; "
            "chip will not respond to I2C traffic\n",
            state->i2c_address);
    free(state);
    return;
  }

  /* Apply initial channel state (all disabled) */
  apply_channel_state(state);

  fprintf(stderr,
          "TCA9548A: initialized at I2C address 0x%02X "
          "(A2=%d A1=%d A0=%d)\n",
          state->i2c_address,
          pin_read(state->pin_a2) ? 1 : 0,
          pin_read(state->pin_a1) ? 1 : 0,
          pin_read(state->pin_a0) ? 1 : 0);
}
