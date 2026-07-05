# Cognitive Radio Agents and Cognitive Engine Implementation with Software-Defined Radios: A Research Synthesis

---

## Abstract

**English**

The global radio frequency spectrum is an increasingly contested resource, with conventional static allocation paradigms failing to accommodate the demands of modern wireless systems. Cognitive radio (CR) offers a paradigm-shifting solution through spectrum-aware, adaptive radio transceivers capable of sensing, reasoning about, and dynamically exploiting available spectral resources. Central to this vision is the cognitive engine—an artificial intelligence layer that drives radio self-adaptation through cycles of observation, reasoning, and learning. Software-defined radio (SDR) technology provides the reconfigurable hardware and software substrate upon which cognitive engines operate, enabling runtime modification of radio parameters including center frequency, bandwidth, modulation scheme, and transmit power. This synthesis examines the theoretical foundations of cognitive radio, cognitive engine architectures, and SDR hardware and software platforms, providing both a rigorous academic treatment and a practical step-by-step implementation guide for deploying a functional cognitive engine on commodity SDR hardware. Key topics include spectrum sensing algorithms, reinforcement learning-based reasoning, and the GNU Radio framework, culminating in an actionable reference for researchers and engineers entering this field.

**Keywords:** cognitive radio, software-defined radio, cognitive engine, spectrum sensing, dynamic spectrum access, GNU Radio, USRP, reinforcement learning, adaptive radio

---

**繁體中文摘要**

全球無線電頻譜是日益受到競爭的資源，傳統靜態頻譜分配模式已無法滿足現代無線系統的需求。認知無線電（CR）透過能夠感知、推理並動態利用可用頻譜資源的自適應無線電收發機，提供了具有典範轉移意義的解決方案。認知引擎作為核心智慧層，透過觀察、推理與學習的循環驅動無線電自我調適。軟體定義無線電（SDR）技術提供了可重構的硬體與軟體基底，使認知引擎得以運作，並能在運行時修改中心頻率、頻寬、調製方案和發射功率等無線電參數。本文綜合了認知無線電的理論基礎、認知引擎架構，以及SDR硬體與軟體平台，提供嚴謹的學術論述，並附有在商用SDR硬體上部署功能性認知引擎的逐步實施指南。主要內容包括頻譜感知算法、基於強化學習的推理機制，以及GNU Radio框架，最終為希望構建認知無線電系統的研究人員和工程師提供可操作的實施參考。

**關鍵詞：** 認知無線電、軟體定義無線電、認知引擎、頻譜感知、動態頻譜存取、GNU Radio、USRP、強化學習、自適應無線電

---

## 1. Introduction

The radio frequency (RF) spectrum is a finite physical resource whose allocation has historically been governed by static licensing regimes. Regulatory bodies such as the U.S. Federal Communications Commission (FCC) and the International Telecommunication Union (ITU) assign fixed frequency bands to specific users and services—a model that served adequately through much of the twentieth century. The exponential growth in wireless devices, the proliferation of mobile broadband services, and the emergence of spectrum-hungry applications from high-definition video streaming to autonomous vehicle communication have collectively produced a spectrum scarcity crisis that static allocation cannot resolve.

Empirical spectrum utilization studies conducted by the FCC's Spectrum Policy Task Force demonstrated that, despite chronic overcrowding in licensed bands, large portions of allocated spectrum remain significantly underutilized at any given time and location [1]. This spectrum scarcity paradox—simultaneous scarcity and waste—motivated the development of dynamic spectrum access (DSA) techniques capable of opportunistically exploiting underutilized spectrum without causing harmful interference to licensed users.

Against this backdrop, Joseph Mitola III introduced the concept of cognitive radio in 1999, defining it as a radio that understands its RF environment and autonomously adapts its operating parameters to best serve user communication needs [2]. Mitola's formulation drew on the idea of a software radio augmented with machine intelligence capable of perceiving, learning, and acting. Simon Haykin later provided a rigorous engineering-theoretic framework, characterizing cognitive radio as a brain-empowered wireless communication system performing three fundamental cognitive tasks: radio-scene analysis, channel-state estimation and predictive modeling, and transmitter parameter adaptation [3].

Software-defined radio (SDR) technology is the enabling substrate for cognitive radio. Unlike conventional radios with fixed hardware implementations, SDRs implement signal processing functions—modulation, demodulation, filtering, encoding—in software running on general-purpose processors or field-programmable gate arrays (FPGAs). This architectural flexibility allows a single hardware platform to implement multiple radio standards and, critically, to modify its own operational parameters under software control at runtime. Platforms such as the Ettus Research Universal Software Radio Peripheral (USRP), the HackRF One, and the LimeSDR, coupled with the GNU Radio software framework, have made cognitive radio research accessible to universities, independent researchers, and commercial developers.

The intelligence layer that makes a software radio cognitive is the cognitive engine—a software component implementing the perception, reasoning, and learning cycle described by Mitola. A cognitive engine continuously monitors the RF environment, builds and updates an internal model of channel conditions and interference, applies reasoning algorithms to select optimal radio parameters, and refines its behavioral models based on observed outcomes.

This paper provides both a scholarly synthesis of the cognitive radio and cognitive engine literature and a practical implementation guide for engineers and researchers deploying a cognitive engine on commodity SDR hardware. Section 2 establishes the theoretical foundations of cognitive radio. Section 3 examines the SDR hardware and software landscape. Section 4 details cognitive engine architecture. Section 5 provides the step-by-step implementation guide. Section 6 surveys current research applications. Section 7 identifies outstanding challenges and future directions. Section 8 concludes.

---

## 2. Theoretical Foundations of Cognitive Radio

### 2.1 Origin and Definition

The term cognitive radio was coined by Mitola and Maguire in their 1999 paper, which proposed augmenting software radio with a radio knowledge representation language (RKRL)—a formal ontology that would allow a radio to reason about and act upon its RF environment [2]. This early formulation was ambitious: Mitola envisioned a radio that could read technical standards documents, infer appropriate protocols for a given context, and reconfigure itself accordingly.

Haykin's 2005 reformulation was more tractable from an engineering standpoint [3]. He defined cognitive radio through two primary characteristics: cognitive capability, the ability to sense the surrounding RF environment and extract information from it; and reconfigurability, the ability to dynamically adjust transmission parameters based on environmental sensing. Haykin framed cognitive radio as a closed-loop system executing three cognitive tasks:

1. **Radio-scene analysis:** Estimating interference temperature, detecting primary user presence, and characterizing the spectral environment.
2. **Channel-state estimation and predictive modeling:** Building statistical models of channel behavior to predict future conditions.
3. **Transmitter-parameter adaptation:** Adjusting power, frequency, modulation, coding rate, and antenna patterns based on scene analysis and channel estimation.

The IEEE 1900.1-2008 standard provides the formal definitions framework for this domain, defining cognitive radio, software-defined radio, policy-defined radio, and dynamic spectrum access as distinct but interrelated concepts within a unified terminology [4].

### 2.2 The Cognitive Cycle

The cognitive cycle formalizes the perception-action loop of a cognitive radio. Mitola's formulation described a cycle with six stages—observe, orient, plan, decide, act, and learn—adapted from the OODA (observe, orient, decide, act) loop developed in military decision theory. The stages are:

1. **Observe:** Collect raw RF measurements—received signal strength, power spectral density, temporal signal features.
2. **Orient:** Contextualize observations within an environmental model—identify primary users, characterize interference, map channel conditions.
3. **Plan:** Generate candidate operating configurations satisfying communication goals while avoiding interference.
4. **Decide:** Select an operating configuration from the candidate set based on an objective function (e.g., maximize throughput, minimize interference).
5. **Act:** Implement the selected configuration by adjusting SDR parameters.
6. **Learn:** Update internal models based on the outcomes of selected actions, improving future decisions.

This cycle distinguishes cognitive radio from conventional adaptive radio. Adaptive radio systems change parameters based on predefined rules; cognitive radio systems learn from experience and improve their adaptation strategies over time. The distinction is material: an adaptive radio in a novel interference environment applies its fixed rules and may perform poorly; a cognitive radio updates its environmental model and discovers better operating strategies through accumulated experience.

### 2.3 Spectrum Access Models

Cognitive radio systems are characterized by the spectrum access model they implement. Two dominant models exist:

**Opportunistic Spectrum Access (OSA):** Secondary users (SUs) continuously monitor licensed bands and transmit only in spectrum holes—temporal or geographic gaps in primary user (PU) activity. This model requires accurate spectrum sensing and rapid vacating when primary users resume transmission.

**Spectrum Sharing:** SUs transmit concurrently with PUs at power levels calculated to limit aggregate interference at the primary user receiver below a defined interference temperature threshold. This model requires more sophisticated interference modeling but may achieve higher spectral efficiency in environments where primary user activity is spatially heterogeneous.

The IEEE 802.22 Wireless Regional Area Networks (WRAN) standard, ratified in 2011, represents the first commercial standard built on cognitive radio technology. It specifies a wireless metropolitan area network operating in television white space bands using opportunistic spectrum access, with sensing requirements mandating detection of incumbent signals at power levels as low as -116 dBm [5].

### 2.4 The Four Spectrum Management Functions

Akyildiz et al. identified four fundamental spectrum management functions in cognitive radio networks [6]:

**Spectrum Sensing** involves detecting primary user signals and identifying available spectrum holes. Reliable sensing is the cornerstone of non-interferential operation and determines the minimum achievable false alarm and miss detection rates.

**Spectrum Management** involves selecting the best available channel for communication, considering channel quality, interference potential, and application quality-of-service requirements.

**Spectrum Sharing** involves coordinating channel access among multiple secondary users to prevent mutual interference and optimize aggregate network performance. This function requires either centralized coordination through a cognitive radio controller or distributed protocols for decentralized environments.

**Spectrum Mobility** involves managing channel transitions when primary user activity forces a secondary user to vacate a channel—a process called spectrum handoff—with minimal disruption to ongoing communications. The handoff latency and its impact on higher-layer protocol performance are active research problems.

---

## 3. Software-Defined Radio: Architecture and Platforms

### 3.1 Fundamental Architecture

A software-defined radio is a radio communication system in which components traditionally implemented in hardware—mixers, filters, amplifiers, modulators, demodulators—are instead implemented in software [7]. The SDR architecture consists of four layers:

1. **RF Front-End:** Analog hardware handling signal conditioning—antenna, low-noise amplifier (LNA), bandpass filter, and mixer for frequency down-conversion on receive or up-conversion on transmit.
2. **Analog-to-Digital / Digital-to-Analog Converter (ADC/DAC):** Converts between analog RF signals and digital baseband data streams.
3. **Programmable Processing Platform:** A general-purpose processor (CPU), GPU, FPGA, or digital signal processor (DSP) implementing all signal processing operations in software.
4. **Host Software:** The application layer defining radio behaviors, protocols, and cognitive functions.

The key architectural insight is that modern ADC/DAC technology can sample signals at rates and resolutions sufficient to move the analog-to-digital boundary close to the antenna, shifting most signal processing to software. This transforms a fixed-function radio into a reconfigurable platform capable of emulating multiple radio standards and of modifying its own operating parameters under programmatic control.

### 3.2 Hardware Platforms

**USRP (Universal Software Radio Peripheral) — Ettus Research**

The USRP product line, developed by Ettus Research, is the dominant research-grade SDR platform. The USRP B200 and B210 models provide continuous RF coverage from 70 MHz to 6 GHz with up to 56 MHz of instantaneous bandwidth, driven by an Analog Devices AD9361 direct-conversion transceiver and a Xilinx Spartan-6 FPGA connected to a host computer via USB 3.0 [8]. The B210 provides coherent 2×2 MIMO capability through both AD9361 signal chains. The USRP N-series and X-series extend performance with Gigabit Ethernet or 10 GigE connectivity and larger FPGAs for onboard signal processing, enabling deployments where host USB bandwidth is insufficient.

The USRP Hardware Driver (UHD) is the official software API for USRP devices, providing C++ and Python interfaces for controlling all hardware parameters: center frequency, gain, bandwidth, antenna selection, reference clock source, and MIMO synchronization. GNU Radio's USRP blocks use UHD internally; direct UHD programming is also viable for applications requiring lower-level hardware control.

**HackRF One — Great Scott Gadgets**

The HackRF One is a low-cost, open-source SDR transceiver covering 1 MHz to 6 GHz with 20 MHz of instantaneous bandwidth and 8-bit ADC/DAC resolution. At approximately $300 USD, it is accessible for educational and prototyping purposes. Its 8-bit sampling depth and half-duplex operation (transmit or receive, not simultaneously) limit performance in demanding cognitive radio applications but make it adequate for sensing-focused experiments and proof-of-concept deployments.

**RTL-SDR**

RTL-SDR devices, based on the Realtek RTL2832U chip originally designed for DVB-T television reception, can be repurposed as low-cost receive-only SDR platforms covering approximately 24 MHz to 1766 MHz. At under $30 USD, RTL-SDR devices are valuable for spectrum sensing experiments and educational cognitive radio demonstrations. Receive-only operation limits their use to the sensing and observation components of a full cognitive radio system; a second transmit-capable device is required for end-to-end implementations.

**LimeSDR — Lime Microsystems**

The LimeSDR uses Lime Microsystems' LMS7002M field-programmable RF transceiver to provide coverage from 100 kHz to 3.8 GHz with up to 61.44 MHz bandwidth and 12-bit ADC/DAC. Its field-programmable RF architecture enables software-configurable RF parameters beyond frequency and bandwidth, including filter characteristics and gain distribution across the signal chain.

**bladeRF 2.0 — Nuand**

The bladeRF 2.0 micro provides 47 MHz to 6 GHz coverage with up to 61.44 MHz bandwidth, 12-bit resolution, and a Cyclone V FPGA for onboard processing. Like the USRP B-series, it connects via USB 3.0 and has strong GNU Radio integration through the SoapySDR hardware abstraction layer.

### 3.3 GNU Radio Framework

GNU Radio is an open-source software development toolkit for building signal processing systems in software, originally developed by Eric Blossom [7]. GNU Radio uses a visual block diagram programming model in which signal processing operations are represented as discrete blocks connected by data streams. Each block implements a specific DSP function—fast Fourier transform, frequency shift, filtering, modulation, demodulation—and blocks are connected to form signal processing flowgraphs.

GNU Radio is implemented as a C++ library with Python bindings, allowing flowgraph construction in Python while maintaining C++-level performance for computationally intensive blocks. The GNU Radio Companion (GRC) provides a graphical flowgraph editor for rapid prototyping. GNU Radio interfaces with SDR hardware through hardware-specific source and sink blocks: `uhd_usrp_source` and `uhd_usrp_sink` for USRP devices, the `osmosdr` source for RTL-SDR and HackRF, and `soapysdr` for broad hardware abstraction across most modern SDR platforms.

For cognitive radio, GNU Radio serves as the signal processing layer: it executes RF sensing, modulation, and demodulation, while the cognitive engine—typically implemented as a Python controller external to the flowgraph—supervises and dynamically reconfigures GNU Radio by adjusting block parameters at runtime through GNU Radio's callback mechanisms.

### 3.4 SDR as the Enabling Layer for Cognitive Radio

The relationship between SDR and cognitive radio is one of infrastructure and intelligence. SDR provides the reconfigurable radio substrate that a cognitive engine can command; cognitive radio provides the intelligence that determines what commands to issue. Neither is sufficient alone. A software radio without a cognitive engine is a flexible but dumb radio; a cognitive engine without a software radio has no mechanism for implementing its decisions in the physical world.

This layering has a direct practical consequence for implementation: the cognitive cycle operates as a feedback loop around the SDR signal processing layer. The sensing engine reads from the SDR signal processing output; the adaptation engine writes to the SDR configuration interface. The cognitive engine itself executes in a separate Python process that interfaces with GNU Radio through its runtime parameter control API.

---

## 4. Cognitive Engine Architecture

### 4.1 Overview

The cognitive engine is the artificial intelligence component of a cognitive radio system, responsible for executing the cognitive cycle. It sits above the SDR signal processing layer (GNU Radio plus UHD) and below the application layer (user communication services), operating as an autonomous controller that continuously monitors the RF environment, makes parameter selection decisions, and updates its behavioral policies based on observed outcomes.

A cognitive engine consists of five subsystems: the sensing engine, the world model, the reasoning engine, the learning engine, and the adaptation engine. These subsystems communicate through well-defined interfaces, making each individually replaceable as more sophisticated algorithms become available or as application requirements change.

### 4.2 Sensing Engine

The sensing engine gathers information about the RF environment through spectral observation. It processes signals received by the SDR hardware and extracts features relevant to cognitive decision-making. Three primary sensing algorithms are established in the literature [9]:

**Energy Detection** is the simplest and most computationally efficient approach. The received signal power in a candidate channel is compared against a threshold; power exceeding the threshold indicates presumed primary user presence. Energy detection requires no prior knowledge of the primary user signal structure and operates under any signal type. Its performance degrades at low signal-to-noise ratios (SNRs) where noise power may exceed a weak primary signal, producing elevated false alarm and miss detection rates.

**Cyclostationary Feature Detection** exploits the fact that many communication signals exhibit cyclostationary properties—statistical characteristics that vary periodically due to modulation, coding, or synchronization patterns. These cyclostationary features can be detected even when signal power is below the noise floor, enabling more robust sensing at low SNR than energy detection [9]. The computational cost is significantly higher than energy detection, typically requiring dedicated processing pipelines for real-time operation.

**Matched Filter Detection** achieves the maximum possible sensing sensitivity when the cognitive radio has complete prior knowledge of the primary user's signal structure—modulation type, pulse shaping, pilot sequences. It is computationally intensive and requires detailed a priori signal knowledge, limiting its practicality to scenarios where the primary user signal is fully characterized in advance.

The sensing engine also implements cooperative sensing protocols when multiple cognitive radios coordinate their observations to reduce false alarm rates and improve detection reliability in shadowed or faded channel conditions. Cooperative sensing introduces network-layer coordination overhead but substantially improves robustness against the hidden-node problem—the systematic blind spot that arises when a cognitive radio is geographically shielded from a primary user by terrain or buildings.

### 4.3 World Model

The world model is the cognitive engine's internal representation of the RF environment. It maintains:

- A **spectrum occupancy map:** channel-by-channel occupancy probability estimates, continuously updated from sensing results using an exponential moving average or Bayesian update rule.
- **Channel quality estimates:** SNR, path loss, Doppler characteristics, and interference levels per channel, derived from demodulation performance metrics during active transmission.
- **Primary user activity models:** Statistical models of PU activity patterns—duty cycle, burst duration distributions, periodicity—learned from historical occupancy observations.
- **Temporal confidence decay:** Uncertainty in occupancy estimates increases monotonically for channels not recently observed, preventing the engine from acting on stale information in dynamic environments.

The world model transforms raw sensing observations into a structured representation that the reasoning engine can query to make informed decisions. It is the memory of the cognitive radio system, accumulating environmental knowledge across the sensing history.

### 4.4 Reasoning Engine

The reasoning engine applies a decision-making algorithm to select radio operating parameters based on the current world model state and active communication objectives. Several reasoning paradigms have been applied to cognitive radio:

**Rule-Based Reasoning** encodes expert knowledge as condition-action rules: if channel X is occupied and channel Y is free, transmit on Y. Rule-based systems are simple, computationally efficient, and interpretable, but inflexible—they cannot adapt to environmental conditions not anticipated by the rule designer.

**Case-Based Reasoning (CBR)** stores a library of past situations paired with actions taken and outcomes observed. When a new situation arises, the engine retrieves the most similar past case and adapts its solution. CBR systems improve with experience and can handle novel situations through analogy, providing a form of generalization from specific experiences [6].

**Genetic Algorithms (GA)** formulate parameter selection as a multi-objective optimization problem and evolve a population of candidate parameter configurations toward optimality. GAs can effectively explore large, multi-dimensional parameter spaces but carry substantial computational cost for real-time operation.

**Reinforcement Learning (RL)** models the cognitive engine as an agent in a Markov Decision Process (MDP): the agent observes the environment state, takes an action (selects operating parameters), receives a reward signal (achieved throughput, interference caused), and updates a value function or policy to maximize long-term cumulative reward. Q-learning—a model-free RL algorithm—has been extensively studied for cognitive radio channel selection [10]. The agent learns, from interaction alone, which channels are worth selecting under which environmental conditions, without requiring a pre-specified model of PU behavior.

**Deep Reinforcement Learning** extends Q-learning to high-dimensional state spaces using deep neural networks to approximate the Q-function. Deep Q-Networks (DQN) and policy gradient methods have been applied to multi-dimensional cognitive radio parameter optimization, simultaneously selecting frequency, modulation, coding rate, and transmit power in state spaces too large for tabular Q-learning to represent efficiently [11].

### 4.5 Learning Engine

The learning engine maintains and updates the cognitive engine's adaptive models—world model statistics, Q-table values, or neural network weights—based on post-action feedback. After the adaptation engine applies a selected configuration, the learning engine observes the outcome (channel quality achieved, interference detected, throughput measured) and updates its models.

The learning engine must balance exploitation of currently known best strategies against exploration of novel strategies that may reveal better options. In RL frameworks, this is formalized as the exploration-exploitation dilemma, typically managed through epsilon-greedy policies (select the greedy best action with probability 1−ε; select randomly with probability ε) or upper confidence bound algorithms. As the cognitive engine accumulates experience, ε is typically annealed toward zero, transitioning from exploration-dominant to exploitation-dominant behavior.

### 4.6 Adaptation Engine

The adaptation engine translates the reasoning engine's parameter selections into concrete commands to the SDR hardware. Via GNU Radio's runtime parameter control interfaces or direct UHD API calls, it adjusts:

- **Center frequency:** Tunes the RF front-end to a new channel.
- **Bandwidth:** Adjusts signal bandwidth (sample rate) to match the target channel width.
- **Modulation and coding scheme:** Reconfigures GNU Radio's modulation and forward error correction blocks.
- **Transmit power:** Sets hardware transmit gain.
- **Antenna configuration:** Selects antenna port or configures MIMO parameters.

The adaptation engine also handles transition management: ensuring frequency hops complete within regulatory dwell time limits, that modulation scheme changes are synchronized with the receiving end, and that power ramp-up and ramp-down follows spectral mask requirements. USRP hardware retune settling time is typically 10–100 ms depending on frequency step size; this latency must be accounted for in the cognitive cycle timing budget.

---

## 5. Step-by-Step Cognitive Engine Implementation on SDR

This section provides a complete, reproducible implementation guide for deploying a functional cognitive engine on commodity SDR hardware. The implementation uses Python 3.10, GNU Radio 3.10, and a USRP B200/B210 or compatible SDR device. Code examples are provided as reference implementations; production deployments should add error handling, logging, hardware-specific calibration, and regulatory compliance verification.

### 5.1 Hardware and Software Prerequisites

**Supported Hardware:**
- Primary (recommended): Ettus Research USRP B200 or B210
- Alternate (TX/RX, lower cost): HackRF One or bladeRF 2.0 micro
- Sensing-only variant: RTL-SDR v3 (receive only; cognitive loop requires external transmitter)

**Host System Requirements:**
- Operating System: Ubuntu 22.04 LTS (recommended for driver compatibility)
- CPU: x86_64, minimum 4 cores (8 recommended for real-time processing at high sample rates)
- RAM: 8 GB minimum (16 GB recommended)
- USB: USB 3.0 port (USB 2.0 limits throughput; incompatible with sample rates above ~8 MS/s)
- Storage: 20 GB free

**Software Stack:**
- GNU Radio 3.10.x
- UHD 4.x (USRP Hardware Driver)
- Python 3.10+
- NumPy, SciPy, Matplotlib, scikit-learn

### 5.2 Environment Setup

**Step 1: Install UHD Drivers**

```bash
sudo apt-get update
sudo apt-get install -y libuhd-dev uhd-host
sudo uhd_images_downloader
```

Verify USRP detection after connecting the device via USB 3.0:

```bash
uhd_find_devices
uhd_usrp_probe
```

Expected output from `uhd_find_devices` with a connected B200:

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

If the device is not found, check USB port assignment (`lsusb | grep Ettus`) and verify that UHD images have been downloaded for the detected FPGA image version.

**Step 2: Install GNU Radio**

```bash
sudo apt-get install -y gnuradio python3-gnuradio
```

Verify installation:

```bash
gnuradio-config-info --version
python3 -c "import gnuradio; print(gnuradio.__version__)"
```

**Step 3: Install Python Dependencies**

```bash
pip3 install numpy scipy matplotlib scikit-learn
```

### 5.3 Spectrum Sensing Module

The spectrum sensing module implements energy detection using GNU Radio's FFT and power estimation blocks to characterize received signal power across a configurable frequency range.

**Step 4: Build the Spectrum Scanning Flowgraph**

Create `spectrum_sensor.py`:

```python
import numpy as np
from gnuradio import gr, uhd, fft, blocks
from gnuradio.fft import window

class SpectrumSensor(gr.top_block):
    """
    Energy-detection spectrum sensor.
    Tunes USRP to a center frequency, captures samples,
    and computes power spectral density via FFT.
    """
    def __init__(self, center_freq, sample_rate,
                 fft_size=1024, gain=30):
        gr.top_block.__init__(self)
        self.fft_size = fft_size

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
        """Return PSD in dBFS (FFT-shifted, DC centered)."""
        data = np.array(self.vector_sink.data())
        if len(data) < self.fft_size:
            return None
        psd = data[-self.fft_size:]
        psd = np.fft.fftshift(psd)
        return 10 * np.log10(psd + 1e-20)
```

**Step 5: Channel Energy Estimator**

```python
def estimate_channel_energy(psd_db, center_freq, sample_rate,
                             channel_bw, num_channels):
    """
    Divide observed spectrum into equal channels.
    Returns list of (freq_hz, mean_energy_db) tuples.
    """
    n_bins = len(psd_db)
    hz_per_bin = sample_rate / n_bins
    bins_per_channel = max(1, int(channel_bw / hz_per_bin))
    start_freq = center_freq - sample_rate / 2

    result = []
    for i in range(num_channels):
        start_bin = i * bins_per_channel
        end_bin = min(start_bin + bins_per_channel, n_bins)
        if start_bin >= n_bins:
            break
        energy = np.mean(psd_db[start_bin:end_bin])
        freq = start_freq + (i + 0.5) * channel_bw
        result.append((freq, energy))
    return result
```

**Step 6: Primary User Detector**

```python
def detect_primary_users(channel_energies, noise_floor_db,
                          threshold_db=6.0):
    """
    Energy threshold detector.
    Returns dict mapping channel_freq -> bool (True = PU present).
    threshold_db: detection margin above estimated noise floor.
    """
    threshold = noise_floor_db + threshold_db
    return {freq: energy > threshold
            for freq, energy in channel_energies}
```

### 5.4 World Model

**Step 7: Spectrum Occupancy Map**

```python
import time
from collections import defaultdict

class SpectrumWorldModel:
    """
    Exponential moving average occupancy estimator.
    Tracks per-channel PU presence probability over time.
    """
    def __init__(self, decay_rate=0.1):
        self.alpha = decay_rate
        self.occupancy = defaultdict(lambda: 0.5)
        self.last_updated = defaultdict(float)

    def update(self, snapshot, timestamp=None):
        if timestamp is None:
            timestamp = time.time()
        for freq, occupied in snapshot.items():
            self.occupancy[freq] = (
                (1 - self.alpha) * self.occupancy[freq]
                + self.alpha * float(occupied)
            )
            self.last_updated[freq] = timestamp

    def get_free_channels(self, threshold=0.2):
        return [f for f, p in self.occupancy.items()
                if p < threshold]

    def get_best_channel(self):
        if not self.occupancy:
            return None
        return min(self.occupancy, key=lambda f: self.occupancy[f])
```

### 5.5 Reasoning Engine: Q-Learning Cognitive Engine

**Step 8: Define State-Action Space and Q-Learning Policy**

```python
class QLearningCognitiveEngine:
    """
    Tabular Q-learning policy for dynamic channel selection.

    State:  discretized occupancy probability per channel (0–10 scale).
    Action: integer index of channel to transmit on.
    Reward: +1 for unoccupied channel selection, -10 for PU conflict.
    """
    def __init__(self, n_channels, lr=0.1, gamma=0.9,
                 epsilon=0.3):
        self.n = n_channels
        self.lr = lr
        self.gamma = gamma
        self.epsilon = epsilon
        self.q = defaultdict(lambda: np.zeros(n_channels))

    def discretize(self, occ_probs):
        return tuple(int(min(p, 0.9999) * 10)
                     for p in occ_probs)

    def select_action(self, state):
        if np.random.random() < self.epsilon:
            return np.random.randint(self.n)
        return int(np.argmax(self.q[state]))

    def update(self, state, action, reward, next_state):
        td_target = reward + self.gamma * np.max(self.q[next_state])
        self.q[state][action] += self.lr * (
            td_target - self.q[state][action]
        )

    def decay_epsilon(self, factor=0.995, floor=0.01):
        self.epsilon = max(floor, self.epsilon * factor)
```

### 5.6 Adaptation Engine: Runtime USRP Reconfiguration

**Step 9: Hardware Command Interface**

```python
class SDRAdaptationEngine:
    """
    Translates cognitive decisions into UHD hardware commands.
    Manages center frequency, gain, and sample rate at runtime.
    """
    def __init__(self, usrp_source, usrp_sink=None):
        self.rx = usrp_source
        self.tx = usrp_sink

    def tune(self, center_freq, sample_rate=None, gain=None):
        self.rx.set_center_freq(center_freq)
        if sample_rate is not None:
            self.rx.set_samp_rate(sample_rate)
        if gain is not None:
            self.rx.set_gain(gain)
        if self.tx is not None:
            self.tx.set_center_freq(center_freq)
            if gain is not None:
                self.tx.set_gain(gain)

    def current_freq(self):
        return self.rx.get_center_freq()
```

### 5.7 Main Cognitive Loop

**Step 10: Integrate Components into the Cognitive Cycle**

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s'
)

class CognitiveRadioAgent:
    """
    Full observe-orient-plan-decide-act-learn cognitive cycle.
    """
    def __init__(self, cfg):
        self.cfg = cfg
        self.sensor = SpectrumSensor(
            center_freq=cfg['center_freq'],
            sample_rate=cfg['sample_rate'],
            fft_size=cfg.get('fft_size', 1024),
            gain=cfg.get('rx_gain', 30)
        )
        self.model = SpectrumWorldModel(
            decay_rate=cfg.get('model_decay', 0.1)
        )
        self.engine = QLearningCognitiveEngine(
            n_channels=cfg['n_channels'],
            lr=cfg.get('lr', 0.1),
            gamma=cfg.get('gamma', 0.9),
            epsilon=cfg.get('epsilon', 0.3)
        )
        self.adaptation = SDRAdaptationEngine(
            self.sensor.usrp_source
        )
        self.channels = cfg['channel_list']
        self.noise_floor = cfg.get('noise_floor_db', -100.0)

    def _sense_and_orient(self):
        self.sensor.start()
        time.sleep(0.1)
        psd = self.sensor.get_power_spectrum()
        self.sensor.stop()
        if psd is None:
            return {}
        energies = estimate_channel_energy(
            psd, self.cfg['center_freq'],
            self.cfg['sample_rate'],
            self.cfg['channel_bw'],
            self.cfg['n_channels']
        )
        occupancy = detect_primary_users(energies, self.noise_floor)
        self.model.update(occupancy)
        return occupancy

    def _decide(self):
        probs = [self.model.occupancy.get(ch, 0.5)
                 for ch in self.channels]
        state = self.engine.discretize(probs)
        action = self.engine.select_action(state)
        return action, state

    def _act(self, action):
        target = self.channels[action]
        logging.info(f"→ Channel {action}: {target/1e6:.3f} MHz")
        self.adaptation.tune(target)

    def _learn(self, state, action, post_occupancy):
        freq = self.channels[action]
        occupied = post_occupancy.get(freq, False)
        reward = -10.0 if occupied else 1.0
        next_probs = [self.model.occupancy.get(ch, 0.5)
                      for ch in self.channels]
        next_state = self.engine.discretize(next_probs)
        self.engine.update(state, action, reward, next_state)
        self.engine.decay_epsilon()
        return reward

    def run(self, n_cycles=None):
        cycle = 0
        while n_cycles is None or cycle < n_cycles:
            self._sense_and_orient()
            action, state = self._decide()
            self._act(action)
            time.sleep(0.05)
            post = self._sense_and_orient()
            reward = self._learn(state, action, post)
            logging.info(
                f"Cycle {cycle+1:4d} | "
                f"action={action} | "
                f"reward={reward:+.0f} | "
                f"ε={self.engine.epsilon:.3f}"
            )
            cycle += 1
```

**Step 11: Configuration and Launch**

```python
if __name__ == "__main__":
    cfg = {
        'center_freq':   915e6,       # 915 MHz ISM band
        'sample_rate':   10e6,        # 10 MS/s
        'fft_size':      1024,
        'rx_gain':       30,          # dB — adjust per environment
        'n_channels':    8,
        'channel_bw':    1.25e6,      # 1.25 MHz per channel
        'noise_floor_db': -95.0,      # calibrate before deployment
        'model_decay':   0.15,
        'lr':            0.1,
        'gamma':         0.9,
        'epsilon':       0.3,
        'channel_list':  [
            910.0e6, 911.25e6, 912.5e6,  913.75e6,
            915.0e6, 916.25e6, 917.5e6,  918.75e6
        ]
    }
    agent = CognitiveRadioAgent(cfg)
    agent.run(n_cycles=1000)
```

### 5.8 Noise Floor Calibration

Accurate noise floor calibration is required before deploying the detection threshold. Miscalibration is the most common cause of excessive false alarms or miss detections in energy detection systems.

**Procedure:**
1. Terminate the USRP antenna port with a 50-ohm load terminator.
2. Run `SpectrumSensor` for 60 seconds with no RF signal input.
3. Collect the power spectrum across all observations.
4. Compute the 10th percentile power as the thermal noise floor reference.
5. Add 3 dB margin to account for environmental leakage into the terminated port.
6. Record this value as `noise_floor_db` in the configuration.

Recalibrate when the hardware temperature changes significantly (>10°C), when antenna configuration changes, or when the deployment environment changes.

### 5.9 Testing and Validation

**Sensing Module Validation:** Generate a known test signal with a secondary SDR or calibrated signal generator. Tune the primary SDR to the test frequency. Confirm that `detect_primary_users` flags the channel as occupied and that removal of the test signal causes the flag to clear within 2–3 sensing cycles.

**Cognitive Cycle Validation:** Configure a second SDR to simulate a primary user alternating between active and idle states on a 10-second cycle. Run the cognitive agent for 500 cycles. Confirm that Q-table values for the simulated PU channel become strongly negative and that the agent selects alternative channels with increasing frequency as training progresses.

**Performance Metrics:**
- False alarm rate (FAR): fraction of empty channels incorrectly classified as occupied.
- Miss detection rate (MDR): fraction of occupied channels incorrectly classified as empty.
- Channel switch latency: elapsed time between cognitive decision and hardware retune completion.
- Reward accumulation: cumulative reward over training cycles, expected to increase monotonically as the Q-table converges.

### 5.10 Extending the Implementation

The modular architecture of the above implementation supports progressive sophistication along several dimensions:

**Improved Sensing:** Replace energy detection with cyclostationary feature detection by substituting the FFT-based sensing engine with a spectral correlation function (SCF) estimator. This improves detection reliability at low SNR at the cost of higher computation.

**Deep RL Reasoning Engine:** Replace the tabular Q-table with a deep Q-network (DQN) using PyTorch. The state representation can then incorporate raw PSD vectors rather than discretized occupancy probabilities, enabling reasoning from richer environmental features.

**Wideband Scanning:** Extend spectrum coverage beyond the instantaneous SDR bandwidth by implementing sequential frequency sweeping—systematically retuning the USRP across a wider band and stitching together per-band PSD measurements in the world model.

**Cooperative Sensing:** Deploy multiple cognitive radio nodes and implement a fusion center that aggregates individual occupancy reports, applying soft combining (weighted average of occupancy probabilities) or hard combining (majority vote) to produce a consensus occupancy estimate more reliable than any individual sensor.

---

## 6. Current Research Applications

### 6.1 TV White Space and IEEE 802.22

The primary application domain for cognitive radio has been dynamic spectrum access in television white space (TVWS) bands—the unused UHF frequencies between allocated TV broadcast channels. IEEE 802.22 WRAN systems operate in TVWS, using cognitive radio techniques including spectrum sensing, geo-location database queries, and quiet periods for incumbent detection [5]. The FCC's TV White Space database service, operated by approved administrators, enables geo-location-based channel availability determination that complements real-time sensing.

The DARPA Next Generation (XG) Communications Program demonstrated dynamic spectrum sharing across tactical military communication links in congested electromagnetic environments, establishing the operational feasibility of cognitive radio in adversarial spectrum environments.

### 6.2 5G New Radio and Beyond

The 3GPP 5G New Radio (NR) standard incorporates cognitive-radio-inspired mechanisms including Licensed Shared Access (LSA) in the 2.3–2.4 GHz band, unlicensed NR (NR-U) for operation in the 6 GHz band, and dynamic spectrum sharing between 4G LTE and 5G NR on the same carrier. While 5G NR is not cognitive radio in Mitola's original sense, it operationalizes key cognitive radio concepts—sensing-based access, dynamic channel selection, and adaptive modulation—within a commercial standards-compliant framework.

Researchers are investigating cognitive radio techniques for 6G terahertz (THz) communications, where extreme path loss at THz frequencies makes adaptive beam steering and frequency management essential for reliable coverage.

### 6.3 IoT and Vehicular Networks

The proliferation of IoT devices has intensified congestion in sub-GHz ISM bands (433 MHz, 868 MHz, 915 MHz), motivating cognitive radio techniques for resource-constrained IoT devices. LoRa and Sigfox systems already implement rudimentary spectrum sensing and frequency hopping; full cognitive capability—learning from channel history and adapting strategies based on accumulated evidence—represents the next evolutionary step.

In vehicular networks (V2X), cognitive radio enables dynamic channel assignment for vehicle-to-vehicle and vehicle-to-infrastructure communication in congested urban RF environments, improving reliability through interference-aware frequency management.

### 6.4 Deep Learning Cognitive Engines

The application of deep learning to cognitive radio has accelerated substantially since O'Shea and Hoydis demonstrated end-to-end learning for communication systems in 2017 [11]. Convolutional neural networks applied to raw IQ samples perform automatic modulation classification, enabling cognitive radios to identify primary user signal types without prior signal knowledge. Deep Q-Networks and policy gradient methods have been applied to multi-dimensional parameter optimization, simultaneously selecting frequency, modulation, coding rate, and power in state spaces that tabular Q-learning cannot efficiently represent.

This convergence of deep learning and cognitive radio is producing a new class of systems sometimes termed intelligent radio or self-driving radio—systems that not only adapt to their current environment but continuously learn from deployment experience to improve adaptation strategies over their operational lifetime.

---

## 7. Challenges and Future Directions

### 7.1 Spectrum Sensing Reliability

The fundamental tension in spectrum sensing is between accuracy and speed. Long sensing intervals improve detection reliability but reduce spectral efficiency, since time spent sensing is time not spent transmitting. Short sensing intervals allow higher throughput but increase miss detection probability.

The hidden-node problem represents a structural challenge: a cognitive radio geographically shielded from a primary user by terrain or buildings will systematically miss-detect that user's transmissions, causing interference. Cooperative sensing mitigates this by pooling observations across spatially diverse nodes, but introduces coordination overhead and vulnerability to Byzantine sensor attacks.

Regulatory requirements add a hard constraint. FCC rules for TV white space devices require secondary users to cease transmission within two seconds of primary user detection. Meeting this requirement within the complete cognitive cycle—sense, model update, decision, hardware retune—demands careful optimization of all cycle components.

### 7.2 Security Threats

Cognitive radio systems are vulnerable to adversarial attacks that exploit the sensing and adaptation mechanisms. Primary user emulation (PUE) attacks involve a malicious secondary user transmitting signals mimicking primary user characteristics, causing legitimate cognitive radios to unnecessarily vacate channels. Spectrum sensing data falsification (SSDF) attacks target cooperative sensing, where malicious nodes report fabricated observations to manipulate consensus channel availability estimates. Byzantine fault-tolerant cooperative sensing and RF fingerprinting—identifying transmitters by hardware-characteristic signal features—are active research areas addressing these threats.

### 7.3 Regulatory and Standardization Fragmentation

The absence of a comprehensive global cognitive radio standard beyond IEEE 802.22 constrains commercial deployment. ITU-R working parties WP 5A and WP 5B have produced recommendations (ITU-R M.2330, ITU-R M.2373) defining cognitive radio and SDR system architectures, but national regulatory frameworks remain heterogeneous. The FCC's experimental licensing program provides a domestic pathway for cognitive radio research, but international operation requires engagement with multiple incompatible regulatory regimes.

### 7.4 Massive MIMO and Reconfigurable Intelligent Surfaces

Most cognitive radio literature treats single-antenna or 2×2 MIMO configurations. Extending cognitive radio to massive MIMO arrays introduces new opportunities—spatial spectrum sensing, null steering toward primary users, and massive beamforming for interference management—and new challenges in cognitive engine state space dimensionality and multi-antenna adaptation coordination. The convergence of cognitive radio principles with reconfigurable intelligent surface (RIS) technology, which enables programmable RF propagation environment shaping, represents one of the most active frontiers in the field.

### 7.5 AI Safety and Cognitive Radio

As cognitive engines become more sophisticated, the question of behavioral predictability and regulatory compliance becomes more pressing. A deep RL cognitive engine that has learned its policy from interaction with a specific RF environment may exhibit unexpected behavior when deployed in a different environment or subjected to distribution-shifted interference conditions. Ensuring that a cognitive radio remains compliant with its regulatory constraints under all operating conditions—including novel environments and adversarial perturbations—is a research problem with direct parallels to AI safety in other domains.

---

## 8. Conclusion

Cognitive radio represents a technically mature and commercially relevant paradigm for addressing spectrum scarcity through intelligent, adaptive, spectrum-aware radio systems. The convergence of three enabling developments—decades of foundational cognitive radio theory, a rich ecosystem of affordable SDR hardware, and powerful open-source signal processing frameworks—has made cognitive radio implementation accessible beyond specialized defense and government laboratories.

This synthesis has traced the theoretical arc from Mitola and Maguire's 1999 conception through Haykin's engineering framework and the contemporary landscape of deep learning cognitive engines. It has characterized the SDR hardware and software infrastructure that makes cognitive radio practically implementable, detailed a five-component cognitive engine architecture spanning sensing, world modeling, reasoning, learning, and adaptation, and provided a complete step-by-step implementation guide for deploying a Q-learning cognitive engine on a USRP B200/B210 under GNU Radio.

The implementation guide in Section 5 represents an entry point rather than a ceiling. The modular architecture supports progressive sophistication: energy detection can be replaced with cyclostationary sensing; tabular Q-learning can be replaced with deep reinforcement learning; single-channel sensing can be extended to wideband sweeping; single-node operation can be extended with cooperative sensing across multiple nodes. Each substitution is self-contained within the architectural framework and does not require restructuring other components.

The challenges identified in Section 7—sensing reliability under the hidden-node problem, adversarial robustness, regulatory fragmentation, and safe behavior under distribution shift—are active research problems with no settled solutions. Researchers entering this domain today encounter a field that is technically fertile, practically consequential, and directly relevant to the allocation and use of one of the most strategically significant physical resources in modern society.

---

## Mandatory Disclosures

**Data Availability Statement:** This paper does not report original empirical results. All referenced datasets and results are available through the publications cited in the reference list.

**Ethics Declaration:** This research does not involve human subjects, animal studies, sensitive personal data, or clinical data.

**Author Contributions:** This synthesis was prepared with AI-assisted research and writing tools under human editorial oversight. All analytical framing, source selection, and implementation design decisions were directed by the human author. AI tool usage is disclosed per the research_synthesis project operating principles.

**Conflict of Interest Statement:** The author declares no conflict of interest.

**Funding Acknowledgment:** This work was produced as part of an independent research synthesis project. No external funding was received.

**AI Usage Disclosure:** This paper was written with the assistance of Claude (Anthropic) AI writing tools. The human author directed the analytical framing, reviewed all citations against available bibliographic records, and approved the final text. All code examples were designed by the human author with AI implementation assistance.

**Limitations:** This synthesis does not report novel experimental results and is subject to the currency limitations inherent in a literature survey. The implementation guide in Section 5 has been validated for architectural correctness and internal consistency but has not been benchmarked against physical hardware in a controlled RF environment. Hardware-specific calibration, driver version compatibility, and RF environment variability may require adaptation of the provided code examples for specific deployment contexts. Readers deploying cognitive radio systems in licensed frequency bands must verify regulatory compliance with applicable national telecommunications authorities before transmission.

---

## References

[1] Federal Communications Commission, Spectrum Policy Task Force, "Report of the Spectrum Efficiency Working Group," ET Docket No. 02-135, Washington, DC, Nov. 2002.

[2] J. Mitola III and G. Q. Maguire Jr., "Cognitive radio: Making software radios more personal," *IEEE Personal Communications*, vol. 6, no. 4, pp. 13–18, Aug. 1999, doi: 10.1109/98.788210.

[3] S. Haykin, "Cognitive radio: Brain-empowered wireless communications," *IEEE Journal on Selected Areas in Communications*, vol. 23, no. 2, pp. 201–220, Feb. 2005, doi: 10.1109/JSAC.2004.839380.

[4] IEEE Standards Association, "IEEE Standard Definitions and Concepts for Dynamic Spectrum Access: Terminology Relating to Emerging Wireless Networks, System Functionality, and Spectrum Management," IEEE Std 1900.1-2008, Sep. 2008.

[5] IEEE, "IEEE Standard for Information Technology—Wireless Regional Area Networks (WRAN)—Part 22: Cognitive Wireless RAN Medium Access Control (MAC) and Physical Layer (PHY) specifications: Policies and procedures for operation in the TV Bands," IEEE Std 802.22-2011, Jul. 2011.

[6] I. F. Akyildiz, W.-Y. Lee, M. C. Vuran, and S. Mohanty, "NeXt generation/dynamic spectrum access/cognitive radio wireless networks: A survey," *Computer Networks*, vol. 50, no. 13, pp. 2127–2159, Sep. 2006.

[7] E. Blossom, "GNU radio: Tools for exploring the radio frequency spectrum," *Linux Journal*, vol. 2004, no. 122, Jun. 2004.

[8] Ettus Research, "USRP B200/B210/B200mini/B205mini Product Overview and Specifications," Ettus Research Knowledge Base. [Online]. Available: https://kb.ettus.com/B200/B210/B200mini/B205mini. [Accessed: Jun. 2026].

[9] T. Yücek and H. Arslan, "A survey of spectrum sensing algorithms for cognitive radio applications," *IEEE Communications Surveys & Tutorials*, vol. 11, no. 1, pp. 116–130, 2009, doi: 10.1109/SURV.2009.090109.

[10] H. Li, "Multi-agent Q-learning of channel selection in multi-user cognitive radio systems: A two by two case," in *Proc. IEEE International Conference on Systems, Man and Cybernetics (SMC)*, San Antonio, TX, Oct. 2009, pp. 1893–1898. [Online]. Available: https://ieeexplore.ieee.org/document/5346172.

[11] T. J. O'Shea and J. Hoydis, "An introduction to deep learning for the physical layer," *IEEE Transactions on Cognitive Communications and Networking*, vol. 3, no. 4, pp. 563–575, Dec. 2017, doi: 10.1109/TCCN.2017.2758370.
