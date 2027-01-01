<!-- Written by `make llms` from site/src/content/docs/buildings/rooms/room-impulse-response.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/buildings/rooms/room-impulse-response/

# Measuring the Room Impulse Response

Every room-acoustic quantity on this site starts from the same measurement:
the **impulse response** (IR) between a source and a receiver. Get it right
and everything downstream (reverberation time, clarity, insulation, speech
metrics) is a matter of arithmetic; get it wrong and no later processing
recovers what the excitation or the microphone position threw away. This
guide covers the acquisition itself, per ISO 18233: the exponential sine
sweep and its deconvolution, the MLS correlation method, and where to place
sources and microphones so the averaged result means something. Turning the
measured IR into room parameters lives in
[Room Acoustics](room-acoustics.md); the same IR measured
either side of a partition becomes sound insulation in
[Field Insulation Measurement (ISO 16283)](../insulation/insulation-field.md).

## Two deterministic excitations (ISO 18233)

A room behaves, to a good approximation, as a **linear time-invariant**
system, so everything about it is contained in its IR. You could fire a
pistol and record the tail, but a deterministic excitation played through
a loudspeaker and *deconvolved* recovers the same IR with 20–30 dB more
effective signal-to-noise ratio (ISO 18233 clause 6.2.3). Two excitations
are provided.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/deconvolution_snr_gain_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/deconvolution_snr_gain.svg" alt="Three recoveries of the same synthetic room impulse response against the same background noise, plotted as smoothed log envelopes against time: a pistol shot recorded directly reaches 46 dB between its peak and the noise floor, a 1 second deconvolved sweep reaches 85 dB, and a 4 second sweep reaches 91 dB, with the floor read in a bracketed window from 1.0 to 1.6 seconds after the room decay has died away" width="90%"></picture>

*The same room, the same background noise, three excitations. The pistol
recovers 46 dB of range; a 1 s deconvolved sweep recovers 85 dB, close to
40 dB more, where clause 6.2.3 says "20 dB to 30 dB or more" may be
obtainable. Two further doublings of the sweep add 6 dB, the 3 dB per
doubling that B.6 gives as the normal figure. The division does not enhance
the noise outside the sweep's range (B.5); when it did, that noise lifted the
floor of the 1 s sweep by 10 dB. The number quoted is the peak-to-floor
distance, with the floor read as the RMS of the bracketed window, long after
the room has stopped.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import fftconvolve
from phonometry import room

fs, n = 48000, 96000
rng = np.random.default_rng(2026)
t = np.arange(n) / fs
system = rng.standard_normal(n) * np.exp(-6.9077 * t / 0.7) * 0.02
system[80] += 1.0; system[1500] += 0.45; system[3200] += 0.28
noise = 10.0 ** (-46.0 / 20.0)          # the room's own background
win = slice(int(1.0 * fs), int(1.6 * fs))

def peak_to_floor(h):
    mag = np.abs(np.asarray(h, dtype=float))
    return 20 * np.log10(mag.max() / np.sqrt(np.mean(mag[win] ** 2)))

shot = system + rng.standard_normal(n) * noise
print(round(peak_to_floor(shot)))                 # 46

for seconds in (1.0, 4.0):
    sweep = room.sweep_signal(fs, 20.0, 20000.0, seconds)
    played = fftconvolve(sweep, system)
    played = played + rng.standard_normal(played.size) * noise
    ir = room.impulse_response(played, sweep, fs, length=n)
    print(seconds, round(peak_to_floor(ir)))      # 1.0 85 / 4.0 91
    plt.plot(t, 20 * np.log10(np.abs(np.asarray(ir)) / np.max(np.abs(np.asarray(ir)))))
plt.show()
```

</details>

**Exponential sine sweep (ESS, Annex B).** The instantaneous frequency
rises exponentially,

$$
f(t) = f_1 \left( \frac{f_2}{f_1} \right)^{t/T},
$$

so the time spent per octave is constant and the excitation mimics
pink noise (constant energy per fractional-octave band). The IR is
recovered by linear (zero-padded, non-circular) spectral division,

$$
H = \frac{Y\ \overline{X}}{\max\left(|X|^2, m\right) + \varepsilon},
$$

where $m$ is zero inside the range the sweep plays and, outside it, the least
the sweep plays inside that range on the same side, or more under the first
frequency of an exponential sweep, and $\varepsilon$ is a small Tikhonov term.

The deconvolution *divides* by the reference spectrum, so wherever the sweep
put next to nothing there is next to nothing to divide by, and dividing anyway
enhances the noise of the recording there: clause B.5 asks for precautions "in
order not to enhance the extraneous noise", and notes that "this will often be
the case close to the boundary of the sweep range". Outside the sweep's range
the division therefore never divides by less than the least the sweep plays
inside it on that side, so what lies outside comes back weighted by the
sweep's own spectrum and its noise is not enhanced. The range ends, on each
side, where what the sweep plays beyond a frequency is less than
`edge_fraction` (default `0.05`) of what it would play there had it gone on as
it goes just inside: level, as much as the band of the same width just inside
holds, or with the slope of the two octaves just inside, whichever leaves less.
That is the fall of a fade or of the skirt of a filter of fourth order or more,
not an emphasis slope, however steep: a sweep that rises with frequency as
clause 6.2.2.1 asks for sound insulation keeps its whole range, and the
one-third octaves it covers move by 0.03 dB at most. A noise or MLS reference,
and a sweep that runs to 0 Hz or the Nyquist frequency with no fade, have no
such fall and are divided as before, but for the 0 Hz bin of an MLS or of a
noise draw that plays next to nothing there. Inside the range not a frequency
changes; `edge_fraction=0` gives the plain division back.

The spectrum of a short sweep does not show where it starts: one of 1 s from
20 Hz falls away below it so slowly that no edge is seen. Its frequency over
time does, so an exponential sweep, up or down, long or short, is recognised by
it, and what comes back from under its first frequency falls as through a
high-pass of fourth order there: 24 dB at the octave below, at least. Silence
before and after the sweep is left out, and so is the noise a captured reference
holds in that silence, down from 45 dB under the level of the sweep: trim to the
sweep a reference with more. A noise, an MLS, a linear sweep, two sweeps in a
row, a sweep of an octave or less shorter than some 15 periods of its first
frequency, and a shaped sweep that plays its first octaves lower than the rest
of it asks, are left with the edge their spectrum shows. A shaped sweep of that
kind of 1 s or less may be too short to be told from an exponential one, and the
lowest one-third octaves it plays then come back low: use `edge_fraction=0` with
it.

That is why the sweep starts **below** the lowest band to be analysed and ends
**above** the highest (typically 20 Hz to 20 kHz for a room analysed from
125 Hz to 4 kHz): the analysis filters need energy across their skirts as well
as at their centres, and a band that lies inside a fade reads low. An
exponential sweep that ends exactly on the upper edge of a one-third-octave
band, which clause B.3.1 allows, reads that band 0.8 dB low and its octave
0.3 dB low; one twelfth of an octave of margin past the outer bands is enough.
A spectrum that bends as an edge does is read as one: a rise steeper than about
12 dB per octave that levels off inside the sweep's range, a fall steeper than
about 18 dB per octave that starts inside it, or a step in level within a third
of an octave, from about 13 dB, and from less when little of the range lies
beyond it (7 dB with a third of an octave). `edge_fraction=0.02` reads rises of
18 dB and falls of 24 dB per octave, and no longer finds the fade of a sweep
into the Nyquist frequency. Raise `regularization` only when the loudspeaker
genuinely cannot reproduce a band inside the sweep's range, and record the
value used, because it changes the result.

The plain division raises a frequency the sweep left empty by up to
$1/(2\sqrt{\varepsilon})$ over the strongest one, 54 dB at the default `1e-6`,
and the background noise of a room is strongest exactly there, under 20 Hz. On
a 15 s sweep from 20 Hz through a decay of $T = 0.5$ s, with brownian noise
60 dB under the recording, the broadband tail of the response from 1.5 s to
1.9 s stands 70.6 dB under its peak by the plain division, 105.2 dB by the
default one and 123.4 dB by the Farina filter. Filtered from 88 Hz to
11.3 kHz the three agree within 0.3 dB, so nothing read in octave or
one-third-octave bands inside the sweep changes. With noise that rises towards
the low frequencies that tail can read as a decay: after a 1 s sweep in a room
of $T$ = 1 s, with noise falling as $1/f^2$ 20 dB under it, the broadband T20
of the plain division is 3.50 s, flagged valid, and 1.00 s by the default one
and by `method="farina"`.

The limit of the range rings, as that of any band-pass does, and what rings
crosses the 50 ms and 80 ms at which the energy ratios divide the response, and
bends the first 10 dB of the decay, which EDT is read from. With a sweep from
20 Hz, in rooms of 0.3 s to 2.5 s, C80 in the 63 Hz octave lies 0.2 dB from the
room's on average and EDT 0.6 %; in the 31.5 Hz octave, whose lower half lies
next to the limit, C80 lies 1.7 dB from it and up to 4 dB, and EDT 7 % and up to
19 %, and in the one-third octaves from 25 Hz to 40 Hz they lie further still. Read
EDT, C50, C80, D50 and Ts in bands whose lower edge lies an octave or more above
the first frequency of the sweep; T20 and T30 stay within 2 % in the octave
bands down to it.

```python
import numpy as np
from scipy import signal
from phonometry import room

fs = 48000
sweep = room.sweep_signal(fs, 20.0, 20000.0, 15.0)
rng = np.random.default_rng(0)
decay = rng.standard_normal(fs) * 1000.0 ** (-np.arange(fs) / fs / 0.5)  # T = 0.5 s
n = sweep.size + 2 * fs
recorded = np.zeros(n)
played = signal.fftconvolve(sweep, decay)
recorded[: played.size] = played
frequencies = np.maximum(np.fft.rfftfreq(n, 1.0 / fs), 1.0)
noise = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) / frequencies, n)  # brownian
recorded += noise * 1e-3 * np.std(recorded) / np.std(noise)                 # 60 dB under

band = signal.butter(4, [88.0, 11300.0], "bandpass", fs=fs, output="sos")
tail = slice(3 * fs // 2, 19 * fs // 10)                                     # 1.5 s to 1.9 s

def tail_db(ir):
    ir = np.asarray(ir)
    peak = np.max(np.abs(ir))
    return [round(float(20 * np.log10(np.std(x[tail]) / peak)), 1)
            for x in (ir, signal.sosfiltfilt(band, ir))]

print(tail_db(room.impulse_response(recorded, sweep, fs, edge_fraction=0.0)))  # [-70.6, -127.0]
print(tail_db(room.impulse_response(recorded, sweep, fs)))                     # [-105.2, -126.7]
print(tail_db(room.impulse_response(recorded, sweep, fs, method="farina",
                                    f_range=(20.0, 20000.0))))                 # [-123.4, -126.7]
```

Because a low-to-high sweep places harmonic distortion at *negative* arrival
times, distortion separates cleanly from the linear IR and is discarded by
keeping only the causal part. The mechanism is one sentence: the instantaneous
frequency of an exponential sweep advances by a fixed number of octaves per
second, so the $k$-th harmonic traces the same frequency path a fixed time
*earlier*, and after deconvolution the distortion collapses into discrete
packets at negative delays separated by

$$
\Delta t_k = T\,\frac{\ln k}{\ln (f_2/f_1)} .
$$

Three practical consequences follow. The separation is proportional to the
sweep length, so a long sweep pushes the packets safely away from $t = 0$
while a very short one lets the second-order packet crowd the linear
response. The packets are the raw material of the swept-sine distortion
analysis, which is why `return_full=True` exists. And this separation is why
a sweep tolerates a loudspeaker driven near its limit, whereas MLS spreads
the same distortion over the whole IR as noise.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/sweep_distortion_separation_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/sweep_distortion_separation.svg" alt="The full deconvolved sequence of a 3 second sweep through a mildly nonlinear chain, plotted on a wrapped time axis with zero in the middle: the linear impulse response at t = 0 with the causal window shaded to its right, and the second, third and fourth harmonic packets as separate clusters at minus 0.30, minus 0.48 and minus 0.60 seconds, each marked with its predicted advance" width="90%"></picture>

*`return_full=True` on the same 3 s, 20 Hz to 20 kHz sweep, with a mild
memoryless nonlinearity in the chain. The H2, H3 and H4 clusters land at
$-\Delta t_k$, and the default return simply keeps the shaded half.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import fftconvolve
# `room` is the import of the main snippet below.

fs, f1, f2, seconds = 48000, 20.0, 20000.0, 3.0
sweep = room.sweep_signal(fs, f1, f2, seconds)
system = np.zeros(int(0.4 * fs))
system[80], system[1400], system[3100] = 1.0, 0.5, 0.32

played = fftconvolve(sweep, system)
played = played + 0.08 * played ** 2 + 0.04 * played ** 3 + 0.02 * played ** 4
full = np.asarray(room.impulse_response(played, sweep, fs, return_full=True))

for order in (2, 3, 4):
    print(order, round(seconds * np.log(order) / np.log(f2 / f1), 2))
# 2 0.3 / 3 0.48 / 4 0.6   -- the predicted advances, in seconds

half = full.size // 2
plt.plot((np.arange(full.size) - half) / fs,
         20 * np.log10(np.abs(np.roll(full, half)) / np.max(np.abs(full))))
plt.xlim(-0.78, 0.42); plt.ylim(-95, 18)
plt.show()
```

</details>

The `"farina"` method reaches the same result by convolving the recording with
the analytic inverse filter; it assumes the reference sweep was generated
with the default amplitude and fade, so use the spectral method for a
non-unit-amplitude or custom-fade sweep.

**Maximum-length sequence (MLS, Annex A).** An order-$N$ binary sequence of
length $2^N-1$ whose circular autocorrelation is a near-perfect delta; the
IR follows from circular cross-correlation of the recorded period with the
sequence. MLS excites at constant amplitude and is quick to average, but it
is more sensitive to time variance (draughts, temperature drift) and cannot
be fed as much power as a sweep. **Prefer the sweep** for rooms and
partitions; reach for MLS when the excitation must be periodic or the
hardware favours a two-level signal.

### Dimensioning the excitation

Both excitations are sized against one number the reader already has: the
room's reverberation time $T$. Get the sizing wrong and nothing looks broken;
the result is simply short.

**The sweep and its silence.** Start the sweep below the lowest analysis band
and end it above the highest. Clause B.3.1 calls a length of **two to four
times the longest expected $T$**, followed by a **silent gap of about one
$T$**, safe practice under moderate background noise; clause 6.2.2.3 makes
the gap normative (the excitation "shall be succeeded by a period of
silence"), and the decay shall be recorded over at least half of $T$. Keep the
record running until every band of interest is at least 30 dB down. Then, per
B.6, each doubling of the sweep buys about 3 dB of effective SNR, and a longer
sweep is preferred over more averages: averaging responses raises the
sensitivity to changes in the environment, while one long sweep does not.

**The MLS period.** A periodic excitation is different, and clause 6.2.2.2 is
normative about it (Eq. (10)): the repetition period **shall not be shorter
than $T$**, so that at least two spectral lines fall inside the bandwidth of
any room mode. Since the period of an order-$N$ sequence is $(2^N-1)/f_\mathrm{s}$,
that fixes the order:

$$
N \geq \frac{\lg\!\left(T f_\mathrm{s} + 1\right)}{\lg 2} .
$$

At 48 kHz, order 16 gives 1.37 s and order 18 gives 5.46 s, and a room with
$T = 1.5$ s needs order 17. Go below that and the tail of one period folds
onto the head of the next: the decay is time-aliased, the level floor rises
and $T$ comes out short, with no visible symptom. Discard the first period as
warm-up, which is what the four-periods-play, three-periods-keep pattern
below does.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_sweep_budget_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_sweep_budget.svg" alt="Three time lanes for a room with T = 1.2 s. The first shows the played sweep of 4.0 seconds, three and a third times T, followed by a silent gap of about one T and a bracketed record window of 5.2 seconds. The second shows a periodic MLS of order 17, period 2.73 seconds, with the first period marked as warm-up and discarded and the second kept, and below it a short order-15 period of 0.68 seconds marked as shorter than T so the tail folds onto the head. The third shows what the deconvolution returns: the linear impulse response and its tail at time zero with the causal part kept, the second, third and fourth harmonic packets at negative arrival times, and the deconvolution's own decaying noise tail" width="94%"></picture>

```python
import numpy as np
# `room` is the import of the figure block above.

def excitation_budget(reverberation, fs=48000, factor=3.0):
    """Sweep length, silence and the MLS order a room of this T needs."""
    sweep_seconds = factor * reverberation                   # B.3.1: 2-4 x T
    silence = reverberation                                  # B.3.1: about T
    order = int(np.ceil(np.log2(reverberation * fs + 1.0)))  # 6.2.2.2 Eq. (10)
    period = (2 ** order - 1) / fs
    return round(sweep_seconds, 2), round(silence, 2), order, round(period, 2)

print(excitation_budget(1.2))    # (3.6, 1.2, 16, 1.37)
print(excitation_budget(1.5))    # (4.5, 1.5, 17, 2.73)
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/excitation_robustness_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/excitation_robustness.svg" alt="Four recovered impulse-response envelopes from the same synthetic room: the sweep recovered under stationary conditions and under a slow warming of 0.3 kelvin lie on top of each other and reach 90 dB below the peak, the stationary MLS follows them to about 75 dB, and the drifted MLS collapses to a flat floor 15 dB below the peak with no decay left" width="90%"></picture>

*What "more sensitive to time variance" costs. A slow warming of about 0.3 K
across the take (a resampling of 500 parts per million, which is what a
falling speed of sound does to the arrival times) leaves the sweep recovery
unchanged and destroys the MLS one, because the correlation averages periods
that no longer line up. ISO 18233 B.7.3.1 states the same result
qualitatively; A.4.3.1 Eq. (A.8) gives the guide limit
$\Delta\vartheta \leq 200/(f\,T)$ °C for a reverberation-time measurement.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import fftconvolve
# `room` is the import of the main snippet below.

fs, n = 48000, 24000
rng = np.random.default_rng(2026)
t = np.arange(n) / fs
system = rng.standard_normal(n) * np.exp(-6.9077 * t / 0.4) * 0.02
system[80] += 1.0; system[1500] += 0.45; system[3200] += 0.28

def drift(x, ppm):                      # the room warming during the take
    i = np.arange(x.size, dtype=float)
    return np.interp(i, i * (1.0 + ppm * 1e-6 * i / x.size), x, left=0.0, right=0.0)

sweep = room.sweep_signal(fs, 20.0, 20000.0, 1.4)
mls = room.mls_signal(16)
for ppm in (0.0, 500.0):
    played = drift(fftconvolve(sweep, system), ppm)
    plt.plot(20 * np.log10(np.abs(np.asarray(
        room.impulse_response(played, sweep, fs, length=n)))))
    # Four periods played, the first discarded as warm-up. The drifted case
    # trips the library's circular-aliasing warning: that warning IS the result.
    rec = drift(fftconvolve(np.tile(mls, 4), system)[mls.size: 4 * mls.size], ppm)
    plt.plot(20 * np.log10(np.abs(np.asarray(
        room.mls_impulse_response(rec, mls, length=n)))))
plt.show()
```

</details>

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_ir_measurement_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_ir_measurement.svg" alt="ISO 18233 indirect measurement chain: an ESS sweep or MLS excitation drives a loudspeaker into the room, a microphone captures the response, and deconvolution (correlation or inverse filter) recovers the impulse response" width="92%"></picture>

```python
import numpy as np
from scipy.signal import fftconvolve
from phonometry import room

fs = 48000
# A 3 s, 20 Hz - 20 kHz sweep is a good broadband room excitation
# sweep: excitation you play through the loudspeaker
sweep = room.sweep_signal(fs, 20.0, 20000.0, 3.0)

# Deconvolve the recorded response back to the impulse response
system = np.zeros(fs); system[100] = 1.0; system[2000] = 0.4   # direct + reflection
# recorded: mic capture of the played sweep (here simulated by convolution with a synthetic room)
recorded = fftconvolve(sweep, system)
ir = room.impulse_response(recorded, sweep, fs, method="spectral")
print(int(np.argmax(np.abs(ir))))                    # 100: direct sound recovered
ir.plot()                     # waveform + Schroeder envelope (figure below)

# Farina inverse-filter variant (needs the sweep band)
ir_f = room.impulse_response(recorded, sweep, fs, method="farina", f_range=(20.0, 20000.0))

# Periodic MLS: excite with >= 2 periods, average, cross-correlate
mls = room.mls_signal(16)                                 # length 2**16 - 1 = 65535
rec = fftconvolve(np.tile(mls, 2), system)[: 2 * mls.size]
ir_m = room.mls_impulse_response(rec, mls)
print(int(np.argmax(np.abs(ir_m))))                  # 100
```

`sweep_signal`/`mls_signal` return plain arrays, ready to write to a WAV file
and play. `impulse_response`/`mls_impulse_response` return an
`ImpulseResponseResult`, which behaves as the IR array (`np.asarray(ir)`,
indexing and `ir.size` all keep working), carries the sample rate and method,
adds a `.plot()` and, from the linear deconvolution, also carries the
reference and the length of the recording, which the room functions read
(next section).
Two more excitations from the transfer-function literature (complementary
Golay pairs, whose deconvolution is exact and noise-free, and sweeps shaped to
an arbitrary target spectrum) live in the
[system-measurement guide](../../signals/spectra/system-measurement.md) and
return the same result types.

### What the room functions read of a deconvolved sweep

A linear deconvolution returns as many samples as were recorded, and only the
first ones hold the response to the whole reference. A recording of $N$
samples holds a reference of $M$ samples whole up to the lag $N - M + 1$; past
it, the response is scaled by the share of the reference the recording still
holds, and of a sweep that share falls band after band, the highest
frequencies first, since they are played last. ISO 18233:2006, B.2, has the
recording run past the sweep "to collect the reverberation until it has
decayed under the noise floor", and of a long sweep "the final gap only shall
accommodate the reverberation at the highest frequencies", the lower ones
having arrived while the sweep was still going up. Read whole, the tail past
that gap looks like a decay: falling, then level where it reaches the noise,
and the decay analysis reads it as one.

Handed the result of `impulse_response()` itself, `decay_curve`,
`room_parameters`, `decay_time`, the energy ratios and the measures of
ISO 3382-1, Annex A, read each band only as far as the recording holds nine
tenths of what the reference played in it, and the broadband response only up
to $N - M + 1$, where the recording stops holding the whole reference. $M$ is
there the sample by which the reference has played all but one millionth of
its energy (60 dB), and not the length of the array: zeros after the sweep, or
the noise after it in a loopback taken as the reference, do not count. The
band is still filtered from the whole response, so no filter rings on a cut.
A band whose decay has not met its background where it is read to has its line
fitted down to there and continued past it, as ISO 3382-1, 5.3.3, continues
the decay of a record that ends before the noise, and C50, C80, D50 and Ts
rest on that line; a band too short for a line is named by the advisory on C,
D and Ts.
The record is judged as a whole on the part the recording holds whole: on
that part if it ends in its background, and otherwise it is read as one
decay, unless the whole record holds no decay at all (a steady sound,
separate arrivals). A later sound past that part is then not looked for: a
room that sounds again after it reads the decay before the later sound, or
both as one, with no advisory, which the tests hold as a known limit. A window that closes past where a band was recorded, the
late window of `stage_support`, a closed window of
`interaural_cross_correlation` or the 80 ms window of
`early_lateral_energy_fraction`, reads NaN there with an `AuditoriumWarning`.
So does a window that runs to the end and opens past it: the late lateral
sound level, or the late `interaural_cross_correlation`, of a band the
recording stops holding within 80 ms of the direct sound is unknown, not
empty.
`np.asarray(ir)`, `ir.ir`, a slice or a file carry the samples alone and are
read as any measured response is: a filtered band that holds its noise after
the decay is read to where that noise falls at once, which leaves most of the
tail out, and the broadband response and a band whose noise fades slowly
instead are read on into the tail. Where the end of the tail is taken for a
later sound, a band shown to hold it is read as the record cut before it, and
every other band on into the tail.

```python
fs = 48000
rng = np.random.default_rng(1)
t = np.arange(int(1.6 * fs)) / fs
system = rng.standard_normal(t.size) * 10.0 ** (-3.0 * t / 1.0)   # T = 1 s
system[0] = 10.0                                                    # the direct sound
sweep = room.sweep_signal(fs, 20.0, 20000.0, 6.0)
recorded = fftconvolve(sweep, system)[: sweep.size + fs]            # 1 s after the sweep
recorded += 10 ** (-30 / 20) * np.std(recorded[: sweep.size]) * rng.standard_normal(recorded.size)

ir = room.impulse_response(recorded, sweep, fs)
print(round((ir.n_recorded_samples - ir.reference.size) / fs, 2))  # 1.0
read = room.room_parameters(ir, fs, limits=(125.0, 8000.0))
bare = room.room_parameters(np.asarray(ir), fs, limits=(125.0, 8000.0))
print(np.round(read.t30, 2), bool(read.t30_valid.all()))   # [1.01 1.01 0.99 1.02 1.01 1.   1.  ] True
print(np.round(bare.t30, 2), bool(bare.t30_valid.all()))   # [1.01 1.02 1.   1.03 1.02 1.01 1.72] True
```

The 8 kHz T30 of this bare array is read from the tail of the deconvolution:
1.72 s for a room of 1 s, flagged valid, with no advisory. Give the room
functions the result itself, and record long enough after the sweep for the decay to reach its
background in every band you read, the highest ones, played last, above
all. The broadband response
is read only as far as the recording runs after the reference, so its T20 and
T30 need the whole decay range in that gap. Where too little was recorded, a
`RoomAcousticsWarning` says how long the recording ran after the reference.
A reference that is no sweep, such as noise, plays every band to its end, so
the recording has to hold the whole decay after it.

A file keeps the samples and not the reference. Store with it the sweep you played
and how many samples you recorded, and build the result again before you analyse it:

```python
stored = np.asarray(ir)                                       # the samples of a file
rebuilt = room.ImpulseResponseResult(stored, fs, "spectral", reference=sweep,
                                     n_recorded_samples=recorded.size)
again = room.room_parameters(rebuilt, fs, limits=(125.0, 8000.0))
print(np.array_equal(again.t30, read.t30))                 # True
```

It matters most after a long sweep in a noisy room. After 30 s of sweep with noise
5 dB under it and 2 s of silence, the array of a room of 1 s written to a 24-bit file
reads T20 25, 41 and 58 times too long at 8 kHz, 4 kHz and 2 kHz, flagged valid.
Built again from the same file, it reads as the result does. The upper octaves of an
array that keeps its full precision, in 64 bits or in 32-bit float, go on to more than
140 dB under their peak and are read to where that noise falls, if the recording ran
long enough after the sweep: with 1 s it can still read 8 kHz up to 24 times too long.
Build the result again in either case.

**The two excitations.** The exponential sweep sweeps its energy up the
spectrum over the whole signal, while the MLS is a flat-spectrum two-level
sequence, visible as the near-constant magnitude on the right.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/excitation_signals_dark.webp"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/excitation_signals.webp" alt="ISO 18233 excitation signals: the exponential sine sweep waveform and its spectrogram showing the exponential frequency rise, and a maximum-length sequence with its flat magnitude spectrum" width="96%"></picture>

<details>
<summary>Show the code for this figure</summary>

```python
from phonometry import room

fs = 48000
sweep = room.sweep_signal(fs, 50.0, 20000.0, 1.0)   # ESS excitation
mls = room.mls_signal(12).astype(float)             # length 2**12 - 1

# One-liner: waveform + spectrogram (sweep), sequence + flat spectrum (MLS)
room.plot_excitation(sweep, fs, kind="sweep")
room.plot_excitation(mls, fs, kind="mls")

# By hand: the sweep spectrogram and the MLS magnitude spectrum
import numpy as np
import matplotlib.pyplot as plt

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))
ax1.specgram(sweep, NFFT=1024, Fs=fs, noverlap=512)
ax1.set(xlabel="Time [s]", ylabel="Frequency [Hz]", title="Sweep spectrogram")
spec = np.abs(np.fft.rfft(mls))
freqs = np.fft.rfftfreq(mls.size, d=1.0 / fs)
ax2.semilogx(freqs[1:], 20 * np.log10(spec[1:] / np.median(spec[1:])))
ax2.set(xlabel="Frequency [Hz]", ylabel="Magnitude [dB]", title="MLS spectrum (flat)")
```

</details>

### An offset in the recording

A recording that sits on an offset, from an interface or a microphone
preamplifier, does not deconvolve into an offset but into the offset through
the inverse filter: a low-frequency artefact along the whole response (Novak
et al. 2015, A.2.3), which takes the low octaves' dynamic range with it.
`remove_dc=True` subtracts the mean of the recording before either method
deconvolves. An exponential sweep does not need it with the default method,
which does not divide by the sweep at 0 Hz: after 5 s of sweep from 20 Hz
through a room of $T = 1$ s, with an offset of 1 % of the recording's peak, the
63 Hz octave keeps the 130 dB of range it has with no offset. With
`edge_fraction=0` that response stands on a constant 63 dB under its peak, which
the room functions take off as they read it. What a sweep of 3 s or less leaves can
lie within 20 dB of the peak, or vary too much to be read as a constant, and it
then stays: `remove_dc=True` cures every one of them. A noise reference, and a
linear sweep, do play 0 Hz or next to it, and there the offset can take half of the
range. `impulse_response` gives an `ImpulseResponseWarning` that names
`remove_dc=True` where the recording ends on a constant that stands over its noise,
unless the reference is an exponential sweep and the method is the Farina filter or
the default division:

```python
import warnings
import numpy as np
from scipy import signal
from phonometry import room

fs = 48000
rng = np.random.default_rng(1)
t = np.arange(int(2.5 * fs)) / fs
system = rng.standard_normal(t.size) * 10.0 ** (-3.0 * t / 1.0)   # T = 1 s
system[0] = 30.0
system /= np.max(np.abs(system))
noise = 0.3 * np.random.default_rng(5).standard_normal(5 * fs)    # the reference
recorded = signal.fftconvolve(noise, system)[: noise.size + t.size]
recorded += 1e-5 * np.std(recorded) * rng.standard_normal(recorded.size)
offset = recorded + 0.01 * np.max(np.abs(recorded))               # 1 % of the peak

def range_63(take, **options):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", room.ImpulseResponseWarning)   # it names remove_dc
        warnings.simplefilter("ignore", room.RoomAcousticsWarning)
        ir = np.asarray(room.impulse_response(take, noise, fs, **options))[: t.size]
        result = room.room_parameters(ir, fs, limits=(63.0, 125.0))
    return round(float(result.dynamic_range[0]))

print(range_63(recorded), range_63(offset), range_63(offset, remove_dc=True))  # 101 53 93
```

Exact zeros put before the recording, to align it, never stood on the offset, and
`remove_dc=True` takes the mean off them too: a step is left where they end, which can
keep the lost range from coming back. Leave those zeros out and pass `remove_dc=True`,
as the warning then says: the response starts that many samples earlier.

It is not the default because the mean of a recording is also what the system
passes at 0 Hz: taken off a take with no offset, it changes the response where
the sweep reaches 0 Hz and the system passes it, 76 dB under the peak of a
0.2 s sweep played back to itself.

## The recovered impulse response

Deconvolving the recording gives the
broadband IR: the direct sound, discrete early reflections and the decaying
diffuse tail. Its `.plot()` shows the waveform above and the log-magnitude
envelope with the Schroeder energy-decay curve below: the straight decay
whose slope becomes the reverberation time in the
[Room Acoustics guide](room-acoustics.md).

**Video:** [Sweep measurement and deconvolution to the impulse response](https://raw.githubusercontent.com/jmrplens/phonometry-assets/9f0f4c16ee89cf45d9a3186e06b265358690345e/images/anim_sweep_deconvolution.webm): An exponential sweep crosses a drawn room while the recorded spectrogram builds, with the discrete reflections appearing as delayed copies of the main ridge; the inverse filter then collapses the whole recording into the impulse response.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/impulse_response_dark.webp"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/impulse_response.webp" alt="Recovered room impulse response: the normalized waveform with the direct sound and reflections labelled, and below it the log-magnitude envelope in dB with the Schroeder energy-decay curve" width="88%"></picture>

<details>
<summary>Show the code for this figure</summary>

```python
import numpy as np
from scipy.signal import fftconvolve
# `room` is the import of the main snippet above.

fs = 48000
sweep = room.sweep_signal(fs, 20.0, 20000.0, 1.5)
# A synthetic room: direct sound + two reflections + a decaying diffuse tail
system = np.zeros(int(0.7 * fs))
system[80], system[1400], system[3100] = 1.0, 0.5, 0.32
ir = room.impulse_response(fftconvolve(sweep, system), sweep, fs, length=system.size)

# One-liner: waveform + log-magnitude / Schroeder decay
ir.plot()

# By hand: the normalized log-magnitude envelope in dB
import matplotlib.pyplot as plt
h = np.asarray(ir)
t = np.arange(h.size) / fs
plt.plot(t, 20 * np.log10(np.abs(h) / np.max(np.abs(h))))
plt.ylim(-80, 5)
plt.xlabel("Time [s]"); plt.ylabel("Level re peak [dB]")
```

</details>

The system of that snippet is three bare impulses, and it comes back limited to
the sweep's range, as the Farina filter returns it: 10 ms after the last
impulse the response still rings 72 dB under its peak. `edge_fraction=0` takes
that limit off, and the response then rings 136 dB under its peak there, but
the regularisation still shapes the ends of the range and the direct sound
reads 0.83 for 1. With `regularization=0` as well, which only a recording
with no noise stands, the impulses come back numerically exact. The room functions
take what either division leaves far under the peak for arithmetic, and read no decay
time from it.

One thing this response is *not*: the impulse response of the room. What the
deconvolution returns is the response of **loudspeaker, room and microphone in
series**: clause A.1 of ISO 18233 says as much for the MLS chain, and the
sweep is no different. For reverberation time that is harmless, because a
fixed linear filter changes the shape of the early part but not the slope of
the band decay, which is why reverberation times transfer between measurement
systems. For the energy parameters it is not: the source's low-frequency
roll-off and its high-frequency directivity redistribute early energy and
shift C50, C80 and $T_\mathrm{S}$, so those do **not** transfer. Two consequences
follow. Quote the source used whenever you report clarity or centre time; and
remove the free-field response of the chain before auralising the response or
comparing it across systems. It is also why the standard specifies the
source's *directivity* rather than its frequency response: directivity varies
between positions and cannot be equalised away.

### `sweep_signal()` / `inverse_filter()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `fs` | int | Hz | > 0 | Sampling frequency |
| `f1` | float | Hz | > 0, at/below lowest band | Sweep start frequency |
| `f2` | float | Hz | `f1 < f2 <= fs/2` | Sweep stop frequency |
| `duration_s` | float | s | 2–4 × the longest expected T | Sweep duration; see "Dimensioning the excitation" above |
| `amplitude` | float | — | default `1.0` | Peak amplitude |
| `fade` | float | — | `[0, 0.5)`, default `0.01` | Half-Hann fade fraction (kills start/stop transients) |

`inverse_filter(fs, f1, f2, duration_s, amplitude=..., fade=...)` takes exactly
the same arguments as `sweep_signal`, because the filter is derived from the
sweep it has to invert: it is the time-reversed sweep with a +6 dB/octave
envelope, which whitens the ESS's −3 dB/octave spectrum so that convolving
sweep with filter yields an impulse (ISO 18233 B.5). You only call it yourself
to inspect the filter or to convolve a recording by hand:
`impulse_response(..., method="farina")` builds it internally from `f_range`.

### `impulse_response()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `recorded` | 1D array | any | non-empty | Recorded system response |
| `reference` | 1D array | any | non-empty | The emitted sweep |
| `fs` | int | Hz | > 0 | Sample rate |
| `method` | str | — | `'spectral'` (default) / `'farina'` | `'farina'` requires `f_range` |
| `f_range` | (float, float) | Hz | default `None` | `(f1, f2)` of the sweep (Farina only) |
| `regularization` | float | — | default `1e-6` | Tikhonov term as a fraction of peak spectral energy (spectral method only) |
| `edge_fraction` | float | — | `[0, 1)`, default `0.05` | Where the reference's range ends (spectral method only): outside it the division never divides by less than the reference plays inside; `0` is the plain division |
| `remove_dc` | bool | — | default `False` | Subtract the mean of the recording before deconvolving (both methods) |
| `length` | int, optional | samples | default `len(recorded)` | Samples of causal IR to return |
| `return_full` | bool | — | default `False` | Return the full sequence (distortion in the tail) |

`mls_signal(order)` takes an integer `order` in 2–20 (sequence length
$2^{\text{order}}-1$); `mls_impulse_response(recorded, mls, length=None)`
needs `recorded` to span an integer number of MLS periods.

## The measuring chain

A deconvolved sweep is only ever as good as what radiated it, and ISO 3382-1
clause 4.2 is specific about all three parts of the chain.

**The source (4.2.1).** It "shall be as close to omnidirectional as possible",
and Table 1 sets how close, as the maximum deviation from omnidirectionality
averaged over gliding 30° arcs in a free field, measured with at least 1.5 m
between source and microphone:

| Frequency [Hz] | 125 | 250 | 500 | 1000 | 2000 | 4000 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Maximum deviation [dB] | ± 1 | ± 1 | ± 1 | ± 3 | ± 5 | ± 6 |

That is why room work uses a **dodecahedron** and why the output of
`sweep_signal` cannot simply be played through a studio monitor: a one-way
monitor is directional well before 1 kHz, and the deviation it would show at
2 and 4 kHz is tens of decibels, not 5 or 6.

**The level (4.2.1).** Without synchronous averaging, the source must give a
level **at least 45 dB above the background in the corresponding frequency
band** if T30 is to be measured, and at least **35 dB** if only T20 is needed.
The 20–30 dB of processing gain measured at the top of this page is what lets
a modest source meet that, but it cannot conjure range in a band where the
room is louder than the source. Nothing in the chain may overload (4.2.2.5).

**The receiving chain (4.2.2.2).** The equipment shall meet the requirements
of a **type 1 (class 1)** sound level meter to IEC 61672-1, with octave or
one-third-octave filters to **IEC 61260**. The microphone shall be
omnidirectional and should be as small as possible, preferably with a
diaphragm no larger than **13 mm**; up to 26 mm is allowed for a pressure-
response capsule, or a free-field capsule fitted with a random-incidence
corrector.

**The heights (4.3).** The **acoustic centre of the source should be 1.5 m**
above the floor, at positions where the room's natural sources would stand,
and with **at least two** source positions. Microphones sit at **1.2 m**,
seated-ear height, at least a quarter wavelength ("normally around 1 m")
from the nearest reflecting surface **including the floor**.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_measurement_section_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_measurement_section.svg" alt="Section through a 10 by 6 by 3.5 metre room: a dodecahedron on a stand with its acoustic centre dimensioned 1.5 metres above the floor and its 2.0 metre d_min exclusion circle clipped to the room, two microphones on stands at 1.2 metres with the 2 metre minimum spacing and the 1 metre clearances to the ceiling, the floor and the end wall, and beneath the section the ISO 3382-1 Table 1 omnidirectionality tolerances of plus or minus 1, 1, 1, 3, 5 and 6 decibels from 125 Hz to 4 kHz together with the level and receiving-chain requirements" width="94%"></picture>

The same 45 dB is what the T30 validity flag checks downstream: the
[Room Acoustics guide](room-acoustics.md) rejects the T30 of a
band whose decay curve starts less than that over its noise, and that
rejection is usually a source-level problem, not a processing one.

## Where to measure

One IR characterises a single source–receiver pair; a
reported room parameter is the spatial average over several. ISO 3382-1
(performance spaces) asks for at least two source positions and microphones
spaced $\geq 2$ m apart, $\geq 1$ m from any surface, at $1.2$ m
(seated-ear) height; ISO 3382-2 fixes the minimum number of source,
microphone and source–microphone combinations per accuracy grade
(survey / engineering / precision) and asks for microphone positions that
avoid symmetric placements.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_measurement_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_measurement.svg" alt="Room-acoustics measurement setup: a top-view room plan with two loudspeaker source positions and six microphone positions with the ISO 3382-1 spacing rules, and the ISO 3382-2 table of minimum positions for the survey, engineering and precision grades" width="94%"></picture>

**Averaging across positions.** The reported per-band parameter is the
arithmetic mean over all source-microphone combinations, and the spread
across positions is part of the answer, not noise: quote it alongside the
mean whenever it exceeds the parameter's JND (ISO 3382-1 Table A.1), because a room can meet a
target on average while individual seats sit far outside it.

Before the four mistakes below, one thing that is *not* a mistake: a single
floor reflection reaching the microphone alongside the direct sound comb-filters
the response, and moving the microphone moves the comb with it. That is the
mechanism behind the first two mistakes.

**Video:** [Comb filtering from a single floor reflection](https://raw.githubusercontent.com/jmrplens/phonometry-assets/9f0f4c16ee89cf45d9a3186e06b265358690345e/images/anim_comb_filtering.webm): Direct sound and one floor reflection reach the microphone; as the microphone height changes, the delay between the two paths shifts and the comb filter in the frequency response moves with it, which is why measurement position matters near reflecting surfaces.

Four placement mistakes bias the mean itself:

- **Correlated positions.** Microphones closer than 2 m to each other
  sample nearly the same sound field twice, so the average looks more
  stable than it is. The 1 m minimum from any surface likewise avoids the
  pressure build-up near a boundary (the comb filter of the clip above)
  that colours everything a too-close microphone records.
- **Symmetric placements.** In a geometrically symmetric room, mirror-image
  positions receive mirror-image reflection patterns; averaging them adds
  no new information. This is why ISO 3382-2 asks for positions that do not
  sit on symmetry lines.
- **Too close to the source.** Inside the direct field EDT collapses and
  C80 saturates upward no matter what the room does. ISO 3382-2 therefore
  keeps every microphone at least $d_\mathrm{min} = 2\sqrt{V/(c\,\hat T)}$ from
  the source, with $\hat T$ an estimate of the expected reverberation time
  (2.0 m for the 10 × 6 × 3.5 m room of the drawings above, V = 210 m³, with
  an expected 0.6 s).
- **Low-frequency luck.** Below the Schroeder frequency (see the
[Room Acoustics guide](room-acoustics.md)) each band
  holds only a handful of room modes, and a microphone on a node of one of
  them sees a different decay than a microphone on an antinode. The spread
  of the 63-125 Hz bands across positions is structurally larger; the cure
  is more positions, not a longer excitation.

The third mistake is the one worth drawing, because it does not look like a
mistake in the result:

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/source_distance_bias_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/source_distance_bias.svg" alt="Two stacked panels sharing a source-receiver distance axis from 0.6 to 7 metres in the same 10 by 6 by 3.5 metre room as the setup drawings. Above, the 500 to 1000 Hz mean T30 stays between 0.54 and 0.65 seconds across the whole sweep while EDT climbs from about 0.3 to about 0.5 seconds; below, clarity C80 falls from 17.8 to about 10.8 decibels. The region inside d_min = 2.0 metres is shaded as excluded and the critical distance of 1.5 metres is marked with a dotted line" width="90%"></picture>

*EDT, T30 and C80 of the room above against source distance, from synthetic
impulse responses. Inside $d_\mathrm{min}$, EDT reads 0.25 s to 0.38 s where the
positions from 3 m outwards read 0.43 s to 0.54 s, 37 % short in the mean, and
C80 is up to 7 dB high (5 dB in the mean), many times the 5 % relative and 1 dB just-noticeable
differences of ISO 3382-1 Table A.1, while T30 wanders by 0.12 s over the
whole sweep with no trend at the close end. That asymmetry is the trap: a
survey that reports only T30 will not notice that the microphone was too
close, and every energy parameter beside it is wrong.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
# `room` is the import of the main snippet above.

dims, alpha, source = (10.0, 6.0, 3.5), 0.32, (2.0, 3.0, 1.5)
volume = float(np.prod(dims))
print(round(2.0 * np.sqrt(volume / (343.0 * 0.6)), 1))     # 2.0 m: d_min

for dist in (0.6, 1.0, 2.0, 4.0, 7.0):
    band = []
    for offset in (-0.7, -0.25, 0.25, 0.7):   # one specular receiver scatters
        res = room.image_source_rir(
            dims, source, (2.0 + dist, 3.0 + offset, 1.2), alpha, fs=48000,
            max_order=40,      # c x 0.58 T / L_min, not the default 20
        )
        par = room.room_parameters(res.ir, res.fs, limits=(125.0, 4000.0))
        mid = (par.frequencies > 400.0) & (par.frequencies < 1200.0)
        band.append([np.mean(par.edt[mid]), np.mean(par.t30[mid]),
                     np.mean(par.c80[mid])])
    print(dist, np.round(np.mean(band, axis=0), 2))
# 0.6 [ 0.32  0.54 17.79]  ...  7.0 [ 0.46  0.65 10.79]
plt.show()
```

</details>

And the fourth is worth counting. The Schroeder frequency is where a room
stops being a handful of resonances and starts being a statistical field, and
the count is stark:

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/modal_count_per_band_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/modal_count_per_band.svg" alt="Bar chart on logarithmic axes of the number of room modes inside each octave band from 63 Hz to 4 kHz for a 7 by 5 by 3 metre room of 105 cubic metres: 13 modes at 63 Hz and 77 at 125 Hz, both below the marked Schroeder frequency of 185 Hz, rising to 514 at 250 Hz, 28412 at 1 kHz and 1749162 at 4 kHz" width="88%"></picture>

*Why "more positions, not a longer excitation". The 4 kHz octave of this room
contains about 1.75 million modes, so the band average does the spatial
averaging for you and every microphone reports nearly the same decay. The
63 Hz octave contains **13**: which of them a given microphone sits on decides
what it measures, and only more microphones can average that out. A longer
sweep buys signal-to-noise ratio, which is a different problem.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
# `room` is the import of the main snippet above.

dims, reverberation = (7.0, 5.0, 3.0), 0.9
bands = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
edge = np.sqrt(2.0)
counts = [room.room_mode_count(dims, frequency=f * edge) - room.room_mode_count(dims, frequency=f / edge)
          for f in bands]
print([round(c) for c in counts])
# [13, 77, 514, 3735, 28412, 221512, 1749162]
print(round(room.schroeder_frequency(reverberation, float(np.prod(dims)))))   # 185

plt.bar(bands, counts, width=bands * 0.62)
plt.xscale("log"); plt.yscale("log")
plt.show()
```

</details>

**The room while you measure it.** ISO 3382-2 clause 4.1: reverberation-time
measurements "should be made in a room containing no people", though **up to
two persons** may be present and still represent the unoccupied state unless
the specification says otherwise. If the result will be used to correct a
level measurement, freeze the occupancy: the same number of people must be
present for both. For **precision** measurements the temperature and relative
humidity in the room shall normally be measured: both because the standard
requires it and because they set the air-absorption term the prediction guides
consume. The exception is stated too: air absorption is negligible when $T$ is
shorter than 1.5 s at 2 kHz and 0.8 s at 4 kHz, and then the climate need not
be recorded.

**The rotating boom.** Clause 4.3.1 allows a moving microphone in place of
discrete positions, with three constraints: a sweep radius of at least
**0.7 m**, a traverse plane **at least 10° off every plane of the room** (wall,
floor, ceiling), and a traverse period of **at least 15 s**. It substitutes
for multiple microphone positions only where the Table 1 grade allows it: for
the interrupted-noise method, and where the result is a correction term.

**What the report must carry (clause 9.2).** A statement of conformity with
ISO 3382-2; enough to identify the room uniquely; a **scaled sketch plan**;
the volume; the condition of the room (furniture, people present); for the
precision method, the temperature and relative humidity; the type of source
and a description of the signal; the **degree of precision** (survey,
engineering or precision) with the source and microphone positions,
preferably shown on that plan together with their heights; the measuring
apparatus and microphones; the evaluation method for the decay curves; how the
result was averaged in each position and over positions; the results table;
and the date and the measuring organisation. The fiche of the
[Room Acoustics guide](room-acoustics.md) carries
most of these as `ReportMetadata` fields, but the scaled plan with the
positions on it has to be supplied alongside it.

## From the impulse response onward

The IR leaves this page in several directions. Band-filtered and
backward-integrated it becomes the decay curve whose slope is the
reverberation time: the
[Room Acoustics guide](room-acoustics.md) picks up exactly
there, and its open-plan sibling walks the
[ISO 3382-3 line of workstations](open-plan-acoustics.md).
Measured either side of a partition, the same sweeps feed the level
differences of
[field sound insulation](../insulation/insulation-field.md). And the
harmonic distortion that the exponential sweep pushes to negative arrival
times is not always discarded: read deliberately, it becomes the THD
analysis of the
[swept-sine distortion guide](../../devices/electroacoustics/swept-sine-distortion.md).

**What the record has to hold for the decay analysis.** Two things, and both
are decided at the measurement. Before the direct sound the record should
hold the background and nothing else: `room_parameters` finds the start of
the direct sound once, on the broadband response, as the first sample within
20 dB of its maximum, and for that the peak has to stand at least 35 dB above
what comes before it. With less, the start lands early, the windows of C50,
C80, D50 and the centre time open on noise, and the function says so with a
`RoomAcousticsWarning`; record more cleanly, or give the start yourself with
`onset_time_s`. Do not cut the record at the arrival instead: a record that
starts on the direct sound has no background left to read, and the function
can no longer tell whether its start is right. After the decay the record
should run on into the background, because the noise floor is read from its
last tenth: a record cut during the decay has no floor to subtract and no
end to truncate at. Of a deconvolved sweep, the record ends, band by band,
where the recording stops holding what the sweep played in that band
([above](#what-the-room-functions-read-of-a-deconvolved-sweep)), so the
silence recorded after the sweep is what has to hold the decay. The Room Acoustics guide shows both cases with numbers, under
[How the decay is analysed](room-acoustics.md#how-the-decay-is-analysed)
and
[How much decay range the noise floor allows](room-acoustics.md#how-much-decay-range-the-noise-floor-allows).

## What this guide covers

- **Covered.** ISO 18233:2006's deterministic acquisition of the room impulse response: the
  Annex B exponential sine sweep (`room.sweep_signal`, `room.inverse_filter`)
  with linear spectral deconvolution (Tikhonov-regularized, and guarded outside
  the sweep's range as clause B.5 asks) and the Farina
  inverse-filter variant (`room.impulse_response`, methods `"spectral"` and
  `"farina"`), and the Annex A maximum-length sequences (`room.mls_signal`,
  orders 2-20, `room.mls_impulse_response` by circular cross-correlation). The
  results are `ImpulseResponseResult` objects that `room.room_parameters` and
  the other room functions read, each band of a deconvolved response only as
  far as the recording holds what the reference played in it (clause B.2). The ISO 18233 sizing rules (clause B.3.1
  sweep length and silence, clause 6.2.2.2 Eq. (10) for the MLS period), the ISO
  3382-1 clause 4.2 equipment requirements and the ISO 3382-1/-2 placement rules
  (spacing, surface distance, the minimum source distance, the rotating-boom
  alternative and the accuracy grades) are quoted for planning, together with
  the clause 9.2 report checklist.

- **Not covered.** Playback and recording themselves (sound-card I/O, level calibration of the
  chain) are outside the library. ISO 18233's time-variance and distortion
  diagnostics are not implemented: the guide explains how the sweep separates
  distortion, but no helper quantifies it (that reading lives in the [swept-sine
  distortion
  guide](../../devices/electroacoustics/swept-sine-distortion.md)). The
  position rules are guidance prose: nothing checks how many positions were
  measured or where.

## See also

- [Room Acoustics](room-acoustics.md): the decay analysis
  and ISO 3382 parameters computed from the IR this page acquires.
- [Open-Plan Office Acoustics (ISO 3382-3)](open-plan-acoustics.md):
  the speech-privacy line measured with the same acquisition.
- [System Measurement](../../signals/spectra/system-measurement.md):
  complementary Golay pairs and spectrally shaped sweeps, returning the same
  result types.
- [Swept-Sine Distortion & Phase](../../devices/electroacoustics/swept-sine-distortion.md):
  the Farina reading of the distortion the sweep separates.
- [Field Insulation Measurement (ISO 16283)](../insulation/insulation-field.md):
  the same measurement either side of a partition.
- [Image Sources & Steady-State Field](room-image-sources.md):
  simulated impulse responses to rehearse the processing chain on.
- [Theory](../../reference/theory/rooms-buildings.md): the Schroeder
  integration the decay analysis applies to this IR.
- [Conformance report](../../CONFORMANCE.md):
  the closed-form deconvolution check this acquisition is validated against, a
  sweep that recovers a known response.
- API reference: [`room`: impulse response](https://phonometry.dev/reference/api/rooms/impulse-response/).
- Theory: [Impulse response and room-acoustic parameters](../../reference/theory/rooms-buildings.md#impulse-response-and-room-acoustic-parameters-iso-18233-iso-3382-1-2-3): the Schroeder backward integration and the deconvolution the sweep method rests on.

## Quick answers

### Should I measure the room impulse response with a sine sweep or an MLS?

Both are ISO 18233 deconvolution methods that recover the impulse response with 20–30 dB more effective signal-to-noise ratio than an impulsive source. Prefer the exponential sine sweep (Annex B): it places harmonic distortion at negative arrival times, where it is discarded. Use MLS (Annex A) when the excitation must be periodic or the hardware favours a two-level signal; it is more sensitive to time variance.

## References

- **International Organization for Standardization. (2006).** [*Acoustics — Application of new measurement methods in building and room acoustics*](https://www.iso.org/standard/40408.html) (ISO 18233:2006).
  The swept-sine and MLS acquisition this page implements.
- **International Organization for Standardization. (2008).** [*Acoustics — Measurement of room acoustic parameters — Part 2: Reverberation time in ordinary rooms*](https://www.iso.org/standard/36201.html) (ISO 3382-2:2008).
  The accuracy grades, position counts and the minimum source distance behind the position-averaging discussion.
- **International Organization for Standardization. (2009).** [*Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces*](https://www.iso.org/standard/40979.html) (ISO 3382-1:2009).
  The source and microphone position requirements quoted in the where-to-measure rules.
- **Novak, A., Lotton, P., & Simon, L. (2015).** Synchronized swept-sine: Theory, application and implementation. *Journal of the Audio Engineering Society*, *63*(10), 786-798. <https://doi.org/10.17743/jaes.2015.0071>
  Appendix A.2.3: an offset in the recording deconvolves into the offset through the inverse filter, behind remove_dc.
