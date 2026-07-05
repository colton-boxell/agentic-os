---
document_type: agent_executable_howto
title: "Cognitive Radio Cognitive Engine on SDR — Agent Implementation Guide"
version: "1.0"
target_agent_size: "120B parameters"
companion_paper: "cognitive_radio_sdr_synthesis.md"
language: en
encoding: utf-8
---

# Agent How-To: Deploy a Cognitive Radio Cognitive Engine on SDR Hardware

## HOW TO READ THIS DOCUMENT

This document is structured for agent execution. Each section declares its own prerequisites. Steps are numbered and atomic. Commands are complete and copy-paste executable. Expected outputs are shown after each verification command. Do not skip steps. Do not assume prior state.

---

## GLOSSARY (resolve ambiguity before proceeding)

| Term | Meaning in this document |
|---|---|
| SDR | Software-Defined Radio hardware device |
| USRP | Universal Software Radio Peripheral (Ettus Research) |
| UHD | USRP Hardware Driver — software API for USRP devices |
| GNU Radio | Open-source signal processing framework |
| PU | Primary User — licensed spectrum occupant |
| SU | Secondary User — the cognitive radio system being built |
| PSD | Power Spectral Density — received power as a function of frequency |
| FFT | Fast Fourier Transform |
| Q-table | Data structure storing learned action values in Q-learning |
| epsilon (ε) | Exploration probability in epsilon-greedy policy |
| cognitive cycle | One full iteration of: sense → orient → decide → act → learn |

---

## PHASE 0: PREREQUISITES CHECK

### 0.1 Hardware Requirements

```
REQUIRED (choose one):
  - Ettus Research USRP B200  (USB 3.0, 70 MHz–6 GHz, 56 MHz BW, TX+RX)
  - Ettus Research USRP B210  (USB 3.0, 70 MHz–6 GHz, 56 MHz BW, TX+RX, 2x2 MIMO)
  - HackRF One                (USB 3.0, 1 MHz–6 GHz, 20 MHz BW, TX+RX, half-duplex)
  - bladeRF 2.0 micro         (USB 3.0, 47 MHz–6 GHz, 61.44 MHz BW, TX+RX)

SENSING-ONLY VARIANT (no TX capability):
  - RTL-SDR v3                (USB 2.0, 24 MHz–1766 MHz, RX only)
  NOTE: RTL-SDR cannot transmit. Cognitive loop requires external TX device.

HOST COMPUTER:
  - OS: Ubuntu 22.04 LTS (required; other distros may have driver issues)
  - CPU: x86_64, minimum 4 cores
  - RAM: 8 GB minimum
  - USB: USB 3.0 port (NOT USB 2.0 — sample rate will be throttled)
  - Storage: 20 GB free
```

### 0.2 Verify Host OS

```bash
lsb_release -a
uname -m
```

EXPECTED OUTPUT:
```
Distributor ID: Ubuntu
Release: 22.04
Codename: jammy
x86_64
```

IF OUTPUT DOES NOT MATCH: This guide is validated for Ubuntu 22.04 LTS x86_64 only. Other configurations are unsupported in this guide.

---

## PHASE 1: DRIVER AND FRAMEWORK INSTALLATION

### 1.1 Install UHD (USRP Hardware Driver)

APPLIES TO: USRP B200, B210
SKIP TO 1.4 IF: Using HackRF, RTL-SDR, or bladeRF

```bash
sudo apt-get update
sudo apt-get install -y libuhd-dev uhd-host
sudo uhd_images_downloader
```

WHAT THIS DOES:
- `libuhd-dev` installs the UHD C++ library and headers
- `uhd-host` installs UHD command-line tools including `uhd_find_devices` and `uhd_usrp_probe`
- `uhd_images_downloader` downloads FPGA bitstream images to the USRP device; REQUIRED before first use

### 1.2 Connect USRP Hardware

```
ACTION: Plug USRP into USB 3.0 port on host computer.
WAIT: 5 seconds for OS to enumerate the USB device.
```

### 1.3 Verify USRP Detection

```bash
uhd_find_devices
```

EXPECTED OUTPUT (USRP B200):
```
--------------------------------------------------
-- UHD Device 0
--------------------------------------------------
Device Address:
    serial: <serial_number>
    name: B200
    product: B200
    type: b200
```

IF "No UHD Devices Found":
- Run: `lsusb | grep -i ettus`
- If Ettus device appears in lsusb but not uhd_find_devices: re-run `sudo uhd_images_downloader`
- If not in lsusb: try different USB cable or USB 3.0 port

### 1.4 Install SoapySDR (for HackRF or RTL-SDR)

APPLIES TO: HackRF One, RTL-SDR, bladeRF
SKIP IF: Using USRP (already covered by UHD)

```bash
sudo apt-get install -y libsoapysdr-dev soapysdr-tools
```

FOR HackRF additionally:
```bash
sudo apt-get install -y hackrf libhackrf-dev soapysdr-module-hackrf
```

FOR RTL-SDR additionally:
```bash
sudo apt-get install -y rtl-sdr librtlsdr-dev soapysdr-module-rtlsdr
```

Verify detection:
```bash
SoapySDRUtil --find
```

EXPECTED: Device entry with driver name matching your hardware (hackrf, rtlsdr, etc.)

### 1.5 Install GNU Radio

```bash
sudo apt-get install -y gnuradio python3-gnuradio
```

Verify installation:
```bash
gnuradio-config-info --version
python3 -c "import gnuradio; print('GNU Radio OK:', gnuradio.__version__)"
```

EXPECTED OUTPUT:
```
3.10.x.x
GNU Radio OK: 3.10.x.x
```

IF IMPORT FAILS: Run `sudo apt-get install -y python3-gnuradio` and retry.

### 1.6 Install Python Dependencies

```bash
pip3 install numpy scipy matplotlib scikit-learn
```

Verify:
```bash
python3 -c "import numpy, scipy, matplotlib, sklearn; print('All dependencies OK')"
```

EXPECTED: `All dependencies OK`

---

## PHASE 2: PROJECT SETUP

### 2.1 Create Project Directory

```bash
mkdir -p ~/cognitive_radio/{src,logs,data,calibration}
cd ~/cognitive_radio
```

### 2.2 Create Source Files

Run the following commands in order. Each command creates one source file.

**File 1: `src/spectrum_sensor.py`**

```bash
cat > ~/cognitive_radio/src/spectrum_sensor.py << 'ENDOFFILE'
import numpy as np
import time
from gnuradio import gr, uhd, fft, blocks
from gnuradio.fft import window


class SpectrumSensor(gr.top_block):
    """
    Energy-detection spectrum sensor using GNU Radio + USRP.
    Captures FFT power spectrum from SDR hardware.
    """
    def __init__(self, center_freq, sample_rate,
                 fft_size=1024, gain=30):
        gr.top_block.__init__(self)
        self.fft_size = fft_size
        self.center_freq = center_freq
        self.sample_rate = sample_rate

        self.usrp_source = uhd.usrp_source(
            ",".join(("", "")),
            uhd.stream_args(cpu_format="fc32", args="")
        )
        self.usrp_source.set_samp_rate(sample_rate)
        self.usrp_source.set_center_freq(center_freq)
        self.usrp_source.set_gain(gain)

        self.s2v = blocks.stream_to_vector(
            gr.sizeof_gr_complex, fft_size
        )
        self.fft_block = fft.fft_vcc(
            fft_size, True,
            window.blackmanharris(fft_size), True
        )
        self.mag_sq = blocks.complex_to_mag_squared(fft_size)
        self.vector_sink = blocks.vector_sink_f(fft_size)

        self.connect(self.usrp_source, self.s2v,
                     self.fft_block, self.mag_sq,
                     self.vector_sink)

    def get_power_spectrum(self):
        """Return FFT-shifted PSD in dBFS. Returns None if insufficient data."""
        data = np.array(self.vector_sink.data())
        if len(data) < self.fft_size:
            return None
        psd = data[-self.fft_size:]
        psd = np.fft.fftshift(psd)
        return 10.0 * np.log10(psd + 1e-20)

    def retune(self, new_center_freq):
        """Change center frequency without restarting the flowgraph."""
        self.usrp_source.set_center_freq(new_center_freq)
        self.center_freq = new_center_freq
        time.sleep(0.02)  # Allow PLL to settle
ENDOFFILE
```

**File 2: `src/sensing_utils.py`**

```bash
cat > ~/cognitive_radio/src/sensing_utils.py << 'ENDOFFILE'
import numpy as np


def estimate_channel_energy(psd_db, center_freq, sample_rate,
                             channel_bw, num_channels):
    """
    Divide PSD into equal-width channels and compute mean energy per channel.

    Parameters
    ----------
    psd_db       : np.ndarray, shape (n_bins,), FFT-shifted PSD in dBFS
    center_freq  : float, center frequency of the observed band (Hz)
    sample_rate  : float, sample rate = total observed bandwidth (Hz)
    channel_bw   : float, width of one channel (Hz)
    num_channels : int, number of channels to extract

    Returns
    -------
    list of (channel_center_freq_hz, mean_energy_db) tuples
    """
    n_bins = len(psd_db)
    hz_per_bin = sample_rate / n_bins
    bins_per_ch = max(1, int(channel_bw / hz_per_bin))
    start_freq = center_freq - sample_rate / 2.0

    result = []
    for i in range(num_channels):
        s = i * bins_per_ch
        e = min(s + bins_per_ch, n_bins)
        if s >= n_bins:
            break
        energy = float(np.mean(psd_db[s:e]))
        freq = start_freq + (i + 0.5) * channel_bw
        result.append((freq, energy))
    return result


def detect_primary_users(channel_energies, noise_floor_db,
                          threshold_db=6.0):
    """
    Apply energy threshold to classify channels as occupied or free.

    Parameters
    ----------
    channel_energies : list of (freq_hz, energy_db) from estimate_channel_energy
    noise_floor_db   : float, calibrated noise floor in dBFS
    threshold_db     : float, detection margin above noise floor

    Returns
    -------
    dict: {freq_hz: bool}  True = primary user detected (channel occupied)
    """
    thresh = noise_floor_db + threshold_db
    return {freq: energy > thresh
            for freq, energy in channel_energies}
ENDOFFILE
```

**File 3: `src/world_model.py`**

```bash
cat > ~/cognitive_radio/src/world_model.py << 'ENDOFFILE'
import time
from collections import defaultdict


class SpectrumWorldModel:
    """
    Exponential moving average occupancy estimator.

    Maintains a probability estimate P(channel_occupied) for each
    observed channel frequency. Probability decays toward the prior
    (0.5) for channels not recently updated.

    Parameters
    ----------
    decay_rate : float in (0, 1), EMA smoothing factor alpha.
                 Higher values weight recent observations more.
    """
    def __init__(self, decay_rate=0.1):
        self.alpha = decay_rate
        self.occupancy = defaultdict(lambda: 0.5)
        self.last_updated = defaultdict(float)

    def update(self, snapshot, timestamp=None):
        """
        Update occupancy estimates from a new sensing snapshot.

        Parameters
        ----------
        snapshot  : dict {freq_hz: bool} from detect_primary_users
        timestamp : float, Unix timestamp (defaults to now)
        """
        if timestamp is None:
            timestamp = time.time()
        for freq, occupied in snapshot.items():
            self.occupancy[freq] = (
                (1.0 - self.alpha) * self.occupancy[freq]
                + self.alpha * float(occupied)
            )
            self.last_updated[freq] = timestamp

    def get_occupancy_vector(self, channel_list):
        """
        Return occupancy probabilities for a specific list of channels,
        in channel_list order. Returns 0.5 for unobserved channels.
        """
        return [self.occupancy[ch] for ch in channel_list]

    def get_best_channel(self, channel_list):
        """Return the channel in channel_list with lowest occupancy probability."""
        probs = self.get_occupancy_vector(channel_list)
        return channel_list[int(min(range(len(probs)),
                                   key=lambda i: probs[i]))]
ENDOFFILE
```

**File 4: `src/cognitive_engine.py`**

```bash
cat > ~/cognitive_radio/src/cognitive_engine.py << 'ENDOFFILE'
import numpy as np
from collections import defaultdict


class QLearningCognitiveEngine:
    """
    Tabular Q-learning policy for dynamic channel selection.

    STATE  : tuple of discretized occupancy probabilities, one per channel.
             Each probability is quantized to integers 0–9 (multiply by 10,
             floor to int, clamp to [0,9]).
    ACTION : integer index into channel_list (0 to n_channels-1).
    REWARD : +1 if selected channel has no PU conflict after action.
             -10 if selected channel has PU conflict after action.

    Parameters
    ----------
    n_channels : int, number of candidate channels
    lr         : float, Q-learning rate (alpha)
    gamma      : float, discount factor
    epsilon    : float, initial exploration probability
    """
    def __init__(self, n_channels, lr=0.1, gamma=0.9,
                 epsilon=0.3):
        self.n = n_channels
        self.lr = lr
        self.gamma = gamma
        self.epsilon = epsilon
        self.q = defaultdict(lambda: np.zeros(n_channels,
                                              dtype=np.float32))
        self.step_count = 0

    def discretize(self, occ_probs):
        """Convert float probability list to hashable discrete state tuple."""
        return tuple(int(min(max(p, 0.0), 0.9999) * 10)
                     for p in occ_probs)

    def select_action(self, state):
        """
        Epsilon-greedy action selection.
        Returns int: index of selected channel.
        """
        if np.random.random() < self.epsilon:
            return int(np.random.randint(self.n))  # explore
        return int(np.argmax(self.q[state]))         # exploit

    def update(self, state, action, reward, next_state):
        """
        Q-learning Bellman update.
        Q(s,a) <- Q(s,a) + lr * [reward + gamma * max_a' Q(s',a') - Q(s,a)]
        """
        td_error = (reward
                    + self.gamma * float(np.max(self.q[next_state]))
                    - self.q[state][action])
        self.q[state][action] += self.lr * td_error
        self.step_count += 1

    def decay_epsilon(self, factor=0.995, floor=0.01):
        """Anneal exploration rate. Call once per cognitive cycle."""
        self.epsilon = max(floor, self.epsilon * factor)

    def q_table_summary(self):
        """Return number of visited states and mean max Q-value."""
        if not self.q:
            return {'visited_states': 0, 'mean_max_q': 0.0}
        max_qs = [float(np.max(v)) for v in self.q.values()]
        return {
            'visited_states': len(self.q),
            'mean_max_q': float(np.mean(max_qs))
        }
ENDOFFILE
```

**File 5: `src/adaptation_engine.py`**

```bash
cat > ~/cognitive_radio/src/adaptation_engine.py << 'ENDOFFILE'
import time


class SDRAdaptationEngine:
    """
    Translates cognitive engine decisions into UHD hardware commands.

    Wraps the USRP source (and optionally sink) objects to provide
    a clean command interface for the cognitive cycle.
    """
    def __init__(self, usrp_source, usrp_sink=None,
                 settle_time_s=0.02):
        self.rx = usrp_source
        self.tx = usrp_sink
        self.settle = settle_time_s  # PLL settle time after retune

    def tune(self, center_freq, sample_rate=None, rx_gain=None,
             tx_gain=None):
        """
        Tune to new center frequency. Optionally update sample rate
        and gain. Blocks for PLL settle time.

        Parameters
        ----------
        center_freq : float, target center frequency in Hz
        sample_rate : float or None, new sample rate in Hz
        rx_gain     : float or None, receive gain in dB
        tx_gain     : float or None, transmit gain in dB (TX device only)
        """
        self.rx.set_center_freq(center_freq)
        if sample_rate is not None:
            self.rx.set_samp_rate(sample_rate)
        if rx_gain is not None:
            self.rx.set_gain(rx_gain)
        if self.tx is not None:
            self.tx.set_center_freq(center_freq)
            if tx_gain is not None:
                self.tx.set_gain(tx_gain)
        time.sleep(self.settle)

    def current_freq(self):
        return float(self.rx.get_center_freq())

    def current_gain(self):
        return float(self.rx.get_gain())

    def current_sample_rate(self):
        return float(self.rx.get_samp_rate())
ENDOFFILE
```

**File 6: `src/cognitive_agent.py`**

```bash
cat > ~/cognitive_radio/src/cognitive_agent.py << 'ENDOFFILE'
import time
import logging
import numpy as np

from spectrum_sensor import SpectrumSensor
from sensing_utils import estimate_channel_energy, detect_primary_users
from world_model import SpectrumWorldModel
from cognitive_engine import QLearningCognitiveEngine
from adaptation_engine import SDRAdaptationEngine

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s'
)
log = logging.getLogger(__name__)


class CognitiveRadioAgent:
    """
    Top-level cognitive radio agent.

    Implements the full cognitive cycle:
        observe → orient → plan → decide → act → learn

    Parameters
    ----------
    cfg : dict with the following keys:
        center_freq     : float, band center frequency (Hz)
        sample_rate     : float, total observed bandwidth (Hz)
        fft_size        : int, FFT size (default 1024)
        rx_gain         : float, receive gain dB (default 30)
        n_channels      : int, number of candidate channels
        channel_bw      : float, per-channel bandwidth (Hz)
        noise_floor_db  : float, calibrated noise floor (dBFS)
        channel_list    : list[float], center freq of each channel (Hz)
        model_decay     : float, world model EMA alpha (default 0.1)
        lr              : float, Q-learning rate (default 0.1)
        gamma           : float, discount factor (default 0.9)
        epsilon         : float, initial exploration rate (default 0.3)
    """
    def __init__(self, cfg):
        self.cfg = cfg
        self.channels = cfg['channel_list']

        self.sensor = SpectrumSensor(
            center_freq=cfg['center_freq'],
            sample_rate=cfg['sample_rate'],
            fft_size=cfg.get('fft_size', 1024),
            gain=cfg.get('rx_gain', 30)
        )
        self.world = SpectrumWorldModel(
            decay_rate=cfg.get('model_decay', 0.1)
        )
        self.engine = QLearningCognitiveEngine(
            n_channels=cfg['n_channels'],
            lr=cfg.get('lr', 0.1),
            gamma=cfg.get('gamma', 0.9),
            epsilon=cfg.get('epsilon', 0.3)
        )
        self.adaptation = SDRAdaptationEngine(
            usrp_source=self.sensor.usrp_source
        )
        self._cycle = 0
        self._cumulative_reward = 0.0

    # ------------------------------------------------------------------ #
    # COGNITIVE CYCLE PHASES                                               #
    # ------------------------------------------------------------------ #

    def _sense(self):
        """OBSERVE: Start flowgraph, collect samples, stop."""
        self.sensor.start()
        time.sleep(0.1)
        psd = self.sensor.get_power_spectrum()
        self.sensor.stop()
        return psd

    def _orient(self, psd):
        """ORIENT: Build occupancy map from PSD."""
        if psd is None:
            log.warning("Sensing returned None — skipping model update")
            return {}
        energies = estimate_channel_energy(
            psd,
            self.cfg['center_freq'],
            self.cfg['sample_rate'],
            self.cfg['channel_bw'],
            self.cfg['n_channels']
        )
        occupancy = detect_primary_users(
            energies,
            self.cfg['noise_floor_db']
        )
        self.world.update(occupancy)
        return occupancy

    def _decide(self):
        """PLAN + DECIDE: Select channel via Q-learning policy."""
        occ_probs = self.world.get_occupancy_vector(self.channels)
        state = self.engine.discretize(occ_probs)
        action = self.engine.select_action(state)
        return action, state

    def _act(self, action):
        """ACT: Tune SDR to selected channel."""
        target = self.channels[action]
        log.info(f"Cycle {self._cycle:5d} | "
                 f"→ ch{action} ({target/1e6:.3f} MHz) | "
                 f"ε={self.engine.epsilon:.3f}")
        self.adaptation.tune(target)

    def _learn(self, state, action, post_occupancy):
        """LEARN: Compute reward and update Q-table."""
        selected_freq = self.channels[action]
        occupied = post_occupancy.get(selected_freq, False)
        reward = -10.0 if occupied else 1.0

        next_probs = self.world.get_occupancy_vector(self.channels)
        next_state = self.engine.discretize(next_probs)
        self.engine.update(state, action, reward, next_state)
        self.engine.decay_epsilon()
        self._cumulative_reward += reward
        return reward

    # ------------------------------------------------------------------ #
    # MAIN LOOP                                                            #
    # ------------------------------------------------------------------ #

    def run(self, n_cycles=None, log_interval=50):
        """
        Execute cognitive cycles.

        Parameters
        ----------
        n_cycles     : int or None. None = run indefinitely.
        log_interval : int, print Q-table summary every N cycles.
        """
        log.info("Cognitive radio agent starting.")
        while n_cycles is None or self._cycle < n_cycles:
            psd = self._sense()
            self._orient(psd)
            action, state = self._decide()
            self._act(action)
            time.sleep(0.05)
            post_psd = self._sense()
            post_occ = self._orient(post_psd)
            reward = self._learn(state, action, post_occ)

            if self._cycle % log_interval == 0:
                summary = self.engine.q_table_summary()
                log.info(
                    f"  [summary] cycle={self._cycle} | "
                    f"cumulative_reward={self._cumulative_reward:.1f} | "
                    f"visited_states={summary['visited_states']} | "
                    f"mean_max_q={summary['mean_max_q']:.3f}"
                )
            self._cycle += 1

        log.info(f"Agent finished. "
                 f"Total cycles: {self._cycle} | "
                 f"Cumulative reward: {self._cumulative_reward:.1f}")
ENDOFFILE
```

**File 7: `src/main.py`**

```bash
cat > ~/cognitive_radio/src/main.py << 'ENDOFFILE'
"""
Entry point for cognitive radio agent.

USAGE:
    cd ~/cognitive_radio/src
    python3 main.py

CONFIGURATION:
    Edit the cfg dict below to match your hardware and RF environment.
    Noise floor MUST be calibrated before running (see calibrate.py).
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from cognitive_agent import CognitiveRadioAgent

cfg = {
    # ---- RF band parameters ---------------------------------------- #
    'center_freq':    915e6,       # 915 MHz ISM band center
    'sample_rate':    10e6,        # 10 MS/s -> 10 MHz total bandwidth
    'fft_size':       1024,
    'rx_gain':        30,          # dB — lower in high-signal environments

    # ---- Channel grid ---------------------------------------------- #
    # 8 channels of 1.25 MHz each, centered at 915 MHz
    # Adjust to your target band and regulatory environment
    'n_channels':     8,
    'channel_bw':     1.25e6,
    'channel_list': [
        910.000e6,
        911.250e6,
        912.500e6,
        913.750e6,
        915.000e6,
        916.250e6,
        917.500e6,
        918.750e6,
    ],

    # ---- Noise floor ----------------------------------------------- #
    # Run calibrate.py with 50-ohm terminator to determine this value.
    # DO NOT GUESS. Incorrect noise floor causes false alarms or misses.
    'noise_floor_db': -95.0,

    # ---- World model ----------------------------------------------- #
    'model_decay':    0.15,        # EMA alpha; higher = more reactive

    # ---- Q-learning ------------------------------------------------ #
    'lr':             0.1,         # learning rate
    'gamma':          0.9,         # discount factor
    'epsilon':        0.3,         # initial exploration probability
}

if __name__ == '__main__':
    agent = CognitiveRadioAgent(cfg)
    agent.run(n_cycles=1000)
ENDOFFILE
```

**File 8: `src/calibrate.py`**

```bash
cat > ~/cognitive_radio/src/calibrate.py << 'ENDOFFILE'
"""
Noise floor calibration script.

PREREQUISITE:
    Connect a 50-ohm load terminator to the USRP antenna port before running.
    Do NOT run with an antenna attached.

USAGE:
    cd ~/cognitive_radio/src
    python3 calibrate.py

OUTPUT:
    Prints calibrated noise_floor_db value.
    Copy this value into main.py cfg['noise_floor_db'].
"""
import numpy as np
import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from spectrum_sensor import SpectrumSensor

CENTER_FREQ   = 915e6   # Hz — match your target band
SAMPLE_RATE   = 10e6    # Hz
FFT_SIZE      = 1024
GAIN          = 30      # dB — MUST match the gain used in main.py
DURATION_S    = 60      # seconds to collect measurements

print("Noise floor calibration")
print("========================")
print(f"Center freq : {CENTER_FREQ/1e6:.1f} MHz")
print(f"Sample rate : {SAMPLE_RATE/1e6:.1f} MS/s")
print(f"Gain        : {GAIN} dB")
print(f"Duration    : {DURATION_S}s")
print("")
print("CONNECT 50-OHM TERMINATOR TO ANTENNA PORT NOW.")
input("Press Enter when terminator is connected...")

sensor = SpectrumSensor(CENTER_FREQ, SAMPLE_RATE, FFT_SIZE, GAIN)
sensor.start()

measurements = []
t_start = time.time()
print(f"Collecting for {DURATION_S} seconds...", end="", flush=True)

while time.time() - t_start < DURATION_S:
    psd = sensor.get_power_spectrum()
    if psd is not None:
        measurements.append(psd)
    time.sleep(0.5)

sensor.stop()
print(" done.")

if not measurements:
    print("ERROR: No measurements collected. Check hardware connection.")
    sys.exit(1)

all_psd = np.array(measurements)
noise_floor = float(np.percentile(all_psd, 10))
noise_floor_with_margin = noise_floor + 3.0

print(f"\nResults:")
print(f"  Raw 10th-percentile noise floor : {noise_floor:.2f} dBFS")
print(f"  Recommended noise_floor_db      : {noise_floor_with_margin:.2f} dBFS")
print(f"\nSet in main.py:")
print(f"  'noise_floor_db': {noise_floor_with_margin:.1f},")
ENDOFFILE
```

---

## PHASE 3: NOISE FLOOR CALIBRATION

**THIS STEP IS MANDATORY. SKIP IT AND THE COGNITIVE ENGINE WILL MALFUNCTION.**

### 3.1 Connect 50-Ohm Terminator

```
ACTION: Remove antenna from USRP.
ACTION: Connect a 50-ohm SMA terminator to the USRP RX antenna port.
PURPOSE: Measures thermal noise with no external signal. Required for accurate threshold setting.
```

### 3.2 Run Calibration Script

```bash
cd ~/cognitive_radio/src
python3 calibrate.py
```

INTERACTIVE PROMPT: Script will ask you to confirm terminator is connected before measuring.

EXPECTED OUTPUT PATTERN:
```
Collecting for 60 seconds... done.

Results:
  Raw 10th-percentile noise floor : -98.43 dBFS
  Recommended noise_floor_db      : -95.43 dBFS

Set in main.py:
  'noise_floor_db': -95.4,
```

### 3.3 Update Configuration

```
ACTION: Open ~/cognitive_radio/src/main.py in a text editor.
ACTION: Find the line:  'noise_floor_db': -95.0,
ACTION: Replace -95.0 with the value from calibration output.
ACTION: Save the file.
```

VERIFICATION:
```bash
grep noise_floor_db ~/cognitive_radio/src/main.py
```

EXPECTED: Line shows your calibrated value (not -95.0 unless that is your actual calibrated value).

---

## PHASE 4: FUNCTIONAL TESTING

### 4.1 Sensing Module Test

**PURPOSE:** Verify spectrum sensor detects a known signal.

**SETUP:**
```
REQUIRED: A second SDR device (any model) or RF signal generator
          capable of transmitting in the 915 MHz ISM band.
ACTION: Configure second device to transmit a carrier at 912.5 MHz.
        Transmit power: any level detectable at the USRP.
```

**TEST:**
```bash
cd ~/cognitive_radio/src
python3 - << 'EOF'
import sys
sys.path.insert(0, '.')
import time
import numpy as np
from spectrum_sensor import SpectrumSensor
from sensing_utils import estimate_channel_energy, detect_primary_users

sensor = SpectrumSensor(center_freq=915e6, sample_rate=10e6, fft_size=1024, gain=30)
sensor.start()
time.sleep(0.5)
psd = sensor.get_power_spectrum()
sensor.stop()

energies = estimate_channel_energy(psd, 915e6, 10e6, 1.25e6, 8)
occupancy = detect_primary_users(energies, noise_floor_db=-95.0)

print("Channel occupancy map:")
for freq, occ in sorted(occupancy.items()):
    status = "OCCUPIED" if occ else "free"
    print(f"  {freq/1e6:.3f} MHz: {status}")
EOF
```

EXPECTED OUTPUT: Channel near 912.5 MHz should show OCCUPIED. All others should show free.

IF ALL CHANNELS SHOW OCCUPIED: Noise floor calibration is incorrect — threshold too low. Rerun calibration.
IF OCCUPIED CHANNEL DOES NOT APPEAR: Gain too low or test signal too weak. Increase rx_gain or test signal power.

### 4.2 World Model Test

```bash
cd ~/cognitive_radio/src
python3 - << 'EOF'
import sys
sys.path.insert(0, '.')
from world_model import SpectrumWorldModel

model = SpectrumWorldModel(decay_rate=0.2)

# Simulate 5 updates: channel A occupied, channel B free
for i in range(5):
    model.update({915e6: True, 912.5e6: False})

print("Occupancy after 5 'A=occupied, B=free' updates:")
print(f"  915.0 MHz (should be > 0.5): {model.occupancy[915e6]:.3f}")
print(f"  912.5 MHz (should be < 0.5): {model.occupancy[912.5e6]:.3f}")
print("PASS" if model.occupancy[915e6] > 0.5 and model.occupancy[912.5e6] < 0.5
      else "FAIL")
EOF
```

EXPECTED: PASS

### 4.3 Q-Learning Engine Test

```bash
cd ~/cognitive_radio/src
python3 - << 'EOF'
import sys
sys.path.insert(0, '.')
import numpy as np
from cognitive_engine import QLearningCognitiveEngine

engine = QLearningCognitiveEngine(n_channels=4, lr=0.5, gamma=0.9, epsilon=0.0)

# Manually set Q[state][action=2] high
state = (5, 5, 5, 5)
engine.q[state][2] = 10.0

action = engine.select_action(state)
print(f"Greedy action (epsilon=0.0, Q[2]=10): {action} (expected 2)")
print("PASS" if action == 2 else "FAIL")
EOF
```

EXPECTED: PASS

---

## PHASE 5: RUN THE COGNITIVE AGENT

### 5.1 Attach Antenna

```
ACTION: Remove 50-ohm terminator from calibration step.
ACTION: Connect appropriate antenna for your target frequency band.
        For 915 MHz ISM: a quarter-wave monopole (approx. 8.2 cm) or
        dipole antenna works well.
CAUTION: Ensure transmit power and frequency comply with local regulations.
         In the US, 915 MHz ISM (902–928 MHz) allows unlicensed operation
         under FCC Part 15 rules. Verify before transmitting.
```

### 5.2 Launch Agent

```bash
cd ~/cognitive_radio/src
python3 main.py
```

EXPECTED LOG OUTPUT FORMAT:
```
2026-06-11 HH:MM:SS INFO Cognitive radio agent starting.
2026-06-11 HH:MM:SS INFO Cycle     0 | → ch3 (913.750 MHz) | ε=0.300
2026-06-11 HH:MM:SS INFO Cycle     1 | → ch7 (918.750 MHz) | ε=0.299
...
2026-06-11 HH:MM:SS INFO   [summary] cycle=50 | cumulative_reward=42.0 | visited_states=12 | mean_max_q=0.741
```

### 5.3 Interpret Output

| Log Field | Meaning | Healthy Range |
|---|---|---|
| `ch{N} (X.XXX MHz)` | Channel selected this cycle | Varies by environment |
| `ε=` | Current exploration probability | Decreases from 0.300 toward 0.010 |
| `cumulative_reward` | Sum of rewards; +1 per clean cycle, -10 per PU conflict | Positive trend over time |
| `visited_states` | Number of unique Q-table states observed | Grows early, stabilizes |
| `mean_max_q` | Average best Q-value; indicates policy maturity | Increases as learning converges |

**HEALTHY BEHAVIOR:**
- Cumulative reward trends upward over the first 200–500 cycles.
- Agent increasingly avoids channels with simulated PU activity.
- Epsilon stabilizes near 0.01 after ~600 cycles at default decay rate.

**UNHEALTHY BEHAVIOR AND REMEDIATION:**

| Symptom | Likely Cause | Fix |
|---|---|---|
| All channels selected equally, reward near zero | epsilon stuck at 0.3 — Q-table not updating | Verify `update()` is being called; check reward values |
| Cumulative reward strongly negative | Noise floor too low — excessive false alarms or all channels appear occupied | Recalibrate noise floor; increase threshold_db in detect_primary_users |
| UHD error on startup | USB 2.0 or USRP not found | Run `uhd_find_devices`; check USB port |
| GNU Radio import error | gnuradio not installed | `sudo apt-get install -y gnuradio python3-gnuradio` |

### 5.4 Stop Agent

```
Press Ctrl+C to stop the agent gracefully.
```

Final summary log will print total cycles and cumulative reward.

---

## PHASE 6: VERIFY LEARNING CONVERGENCE

### 6.1 Add Simulated Primary User (Optional Validation Experiment)

Run this in a separate terminal while the agent is stopped. Configure a second SDR to periodically occupy channel index 0 (910 MHz):

```
SECOND SDR:  Transmit carrier at 910.0 MHz for 30s, idle for 30s, repeat.
FIRST SDR:   Run agent for 500 cycles.
EXPECTED:    Agent should select ch0 (910 MHz) decreasingly often over 500 cycles.
```

### 6.2 Extract Q-Table for Analysis

After running 1000 cycles, inspect the learned Q-table:

```bash
cd ~/cognitive_radio/src
python3 - << 'EOF'
import sys
sys.path.insert(0, '.')
import pickle

# Load saved Q-table (add save logic to main.py if needed — see extension below)
# For now, run a mini re-training and inspect

from cognitive_engine import QLearningCognitiveEngine
import numpy as np

engine = QLearningCognitiveEngine(n_channels=8)
# Simulate: channel 0 always occupied, channels 1-7 free
for _ in range(500):
    probs = [0.9] + [0.1] * 7  # ch0 occupied
    state = engine.discretize(probs)
    action = engine.select_action(state)
    reward = -10.0 if action == 0 else 1.0
    next_state = engine.discretize(probs)
    engine.update(state, action, reward, next_state)
    engine.decay_epsilon()

state = engine.discretize([0.9] + [0.1] * 7)
print("Q-values for state with ch0 occupied:")
for i, q in enumerate(engine.q[state]):
    print(f"  ch{i}: Q={q:.3f}")
print(f"\nGreedy action: ch{engine.select_action(state)} (should be 1–7)")
EOF
```

EXPECTED: Q-value for ch0 is strongly negative; Q-values for ch1–ch7 are positive. Greedy action is not ch0.

---

## PHASE 7: EXTENSIONS (OPTIONAL)

### 7.1 Save and Load Q-Table

Add to `cognitive_agent.py`:

```python
import pickle

def save_q_table(self, path):
    with open(path, 'wb') as f:
        pickle.dump(dict(self.engine.q), f)
    log.info(f"Q-table saved to {path}")

def load_q_table(self, path):
    with open(path, 'rb') as f:
        saved = pickle.load(f)
    self.engine.q.update(saved)
    log.info(f"Q-table loaded from {path} ({len(saved)} states)")
```

### 7.2 Replace Energy Detection with Cyclostationary Detection

Cyclostationary detection improves sensing at low SNR but requires more computation. To implement:

1. Replace `spectrum_sensor.py` sensing block with a spectral correlation function (SCF) computation.
2. The SCF evaluates the cyclic autocorrelation at multiple cyclic frequencies.
3. Signal presence is declared when SCF magnitude at known cyclic frequencies (e.g., symbol rate harmonics) exceeds threshold.

Reference implementation: GNU Radio's `gr-inspector` module provides SCF blocks.

Install: `sudo pip3 install gr-inspector` (verify version compatibility with GNU Radio 3.10)

### 7.3 Replace Q-Learning with Deep Q-Network (DQN)

For high-dimensional state spaces (many channels, continuous PSD features):

1. Install PyTorch: `pip3 install torch`
2. Replace `QLearningCognitiveEngine` with a DQN that accepts the raw PSD vector as state.
3. State dimension: FFT_SIZE (e.g., 1024). Action dimension: n_channels (e.g., 8).
4. Architecture: 2–3 fully connected layers with ReLU activation.
5. Training: Experience replay buffer, target network, Huber loss.

---

## APPENDIX A: FILE STRUCTURE SUMMARY

```
~/cognitive_radio/
├── src/
│   ├── spectrum_sensor.py      # GNU Radio SDR sensing flowgraph
│   ├── sensing_utils.py        # Energy estimator, PU detector
│   ├── world_model.py          # EMA occupancy tracker
│   ├── cognitive_engine.py     # Q-learning policy
│   ├── adaptation_engine.py    # UHD hardware command interface
│   ├── cognitive_agent.py      # Cognitive cycle orchestrator
│   ├── main.py                 # Entry point + configuration
│   └── calibrate.py            # Noise floor calibration utility
├── logs/                       # Agent run logs
├── data/                       # Saved Q-tables, PSD captures
└── calibration/                # Calibration measurement outputs
```

## APPENDIX B: QUICK REFERENCE — COGNITIVE CYCLE

```
CYCLE STEP     FUNCTION              INPUT               OUTPUT
----------     ---------             -----               ------
OBSERVE        _sense()              (hardware)          psd [dBFS array]
ORIENT         _orient(psd)          psd                 occupancy {freq: bool}
PLAN/DECIDE    _decide()             world_model state   (action int, state tuple)
ACT            _act(action)          action int          (hardware tuned)
OBSERVE POST   _sense()              (hardware)          post_psd
ORIENT POST    _orient(post_psd)     post_psd            post_occupancy
LEARN          _learn(s,a,post_occ)  state,action,post   reward float
```

## APPENDIX C: REGULATORY COMPLIANCE NOTICE

```
BEFORE TRANSMITTING:
  - Verify your target frequency band permits unlicensed secondary use
    under local telecommunications regulations.
  - In the United States: 902–928 MHz ISM band (FCC Part 15) permits
    unlicensed operation at power levels up to 1W (30 dBm) conducted.
  - In the European Union: 868 MHz SRD band permits low-power unlicensed
    operation under ETSI EN 300 220.
  - For any other band: consult your national telecommunications authority.
  - Cognitive radio experimentation in licensed TV bands requires
    an FCC Experimental License (STA) in the United States.
  - Violation of spectrum regulations may result in FCC enforcement action.

THIS GUIDE IS PROVIDED FOR EDUCATIONAL AND RESEARCH PURPOSES.
THE AUTHOR ACCEPTS NO LIABILITY FOR REGULATORY VIOLATIONS BY USERS.
```

## APPENDIX D: DEPENDENCY VERSIONS TESTED

```
Ubuntu          : 22.04 LTS (Jammy Jellyfish)
GNU Radio       : 3.10.x
UHD             : 4.x
Python          : 3.10.x
NumPy           : 1.24.x
SciPy           : 1.10.x
Hardware        : USRP B200 (firmware 8.0), USRP B210 (firmware 8.0)
```
