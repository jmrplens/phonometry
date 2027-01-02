<!-- Written by `make llms` from site/src/content/docs/buildings/rooms/spatial-impression.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/buildings/rooms/spatial-impression/

# Spatial impression (ISO 3382-1)

Two halls can have the same reverberation time, the same clarity and the
same [sound strength](sound-strength.md) and still
sound nothing alike, because those quantities do not care **where** the
sound comes from. A narrow hall throws early reflections at the listener's
ears from the side; a wide one throws them from above and in front. The
first sounds broad and enveloping, the second sounds flat, and no
omnidirectional microphone can tell them apart.

ISO 3382-1 measures the difference with a second microphone. Annex A.2.4
and A.2.5 use a figure-of-eight pattern alongside the omnidirectional one,
and Annex B uses a head with a microphone at each ear canal.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_second_microphone_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_second_microphone.svg" alt="Four panels, one per measure. G, sound strength: an omnidirectional source with concentric dashed rings around it and a microphone 10 m away in a free field, with the note that a distance d of at least 3 m may be used instead and corrected by twenty times the logarithm of d over ten, and that the free-field measurement is averaged around the source every 12.5 degrees. J LF and L J, lateral energy: the source at the left, the direct sound dashed across to a microphone position, and beside the omnidirectional capsule a figure-of-eight pattern drawn as two lobes with its null pointing back along the direct sound. IACC, interaural correlation: a head seen from above on a stand over hatched floor with a microphone at each ear canal, dimensioned 1.2 m above the floor. ST, support on the platform: a stage platform with an omnidirectional source and a microphone 1.0 m apart, an arrow saying that anything else reflecting must be more than 2 m away, and the two integration windows, the direct sound from 0 to 10 ms with the floor reflection included and the reflected sound from 20 to 100 ms for early support and from 100 ms on for late. Underneath, a note that one impulse response gives the reverberation time while these four give what the room does to a listener, each with its own setup." width="100%"></picture>

*The second and third cells are this page: the lateral fractions need a figure of
eight aimed a particular way, and the correlation needs two ears.*

## 1. Two weightings for one reflection

The figure-of-eight microphone is aimed with its **null** at the source, so
the direct sound weighs nothing and its output follows the cosine of the
angle each reflection arrives at. Squaring the pressure, as Equation (A.14)
does, weights that reflection by $\cos^2 \theta$:

$$
J_\mathrm{LF} = \frac{\int_{0.005}^{0.080} p_\mathrm{L}^2(t)\ \mathrm{d}t}
                     {\int_{0}^{0.080} p^2(t)\ \mathrm{d}t}.
$$

Multiplying it by the omnidirectional response instead, as Equation (A.15)
does, weights it by the cosine itself, which A.2.4 calls subjectively more
accurate:

$$
J_\mathrm{LFC} = \frac{\int_{0.005}^{0.080}
                       \left| p_\mathrm{L}(t) \cdot p(t) \right|\ \mathrm{d}t}
                      {\int_{0}^{0.080} p^2(t)\ \mathrm{d}t}.
$$

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/lateral_energy_measures_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/lateral_energy_measures.svg" alt="Three panels. Left: the weight one reflection carries against its angle of incidence from the axis of maximum sensitivity of the figure-of-eight microphone, as the square of the cosine for the lateral fraction and as the cosine itself for the cosine-weighted variant, both peaking at one on that axis and falling to zero on the two nulls at plus and minus ninety degrees, where the source sits. Middle: both fractions band by band for a hall with two seconds of decay, over the shaded 0.05 to 0.35 typical range of Table A.1. Right: the interaural correlation function of the 500 Hz octave band across the plus and minus one millisecond search window, for one signal fed to both ears and for two independent ones, with the maximum of each marked" width="100%"></picture>

*The two weightings, both fractions band by band, and the window the
interaural coefficient is the maximum over.*

```python
import numpy as np
from phonometry import room

fs = 48000
# One reflection of half the direct amplitude, 20 ms late, arriving at 45
# degrees from the microphone axis. The figure-of-eight microphone sees it at
# 0.5 cos(45); the omnidirectional one at 0.5, on top of the unit direct.
n = int(0.3 * fs)
omni, lateral = np.zeros(n), np.zeros(n)
omni[100] = 1.0
omni[100 + int(0.020 * fs)] = 0.5
lateral[100 + int(0.020 * fs)] = 0.5 * np.cos(np.deg2rad(45.0))

squared = room.early_lateral_energy_fraction(omni, lateral, fs, limits=None)
cosine = room.early_lateral_energy_fraction(
    omni, lateral, fs, weighting="cosine", limits=None
)
print(squared.energy_fraction.round(4))     # [0.1]     = 0.25 cos^2(45) / 1.25
print(cosine.energy_fraction.round(4))      # [0.1414]  = 0.25 cos(45) / 1.25
```

**The two lower limits differ, and that is printed.** The numerator starts
at 5 ms and the denominator at 0: the direct sound belongs to the total
early energy but not to the lateral share, and the 5 ms keeps whatever
leaks through the microphone's null out of the numerator.

**Time zero comes from the omnidirectional response.** A figure-of-eight
microphone aimed as A.2.4 asks has no direct sound to trigger on, so its own
onset detector lands on the first strong reflection and shifts both
integration limits by that much. Both functions here take their time zero
from the response you pass first, found on it as
[`room_parameters`](room-acoustics.md) finds it or given as
`onset_time_s`, and count both records from that one start: they have to share
a time axis, as two channels of one recording do, or a second pass aligned to
the first.

Give the start where the first arrival is screened. A balustrade or a pillar
can leave it more than 20 dB under a later one, and the search, which takes the
first sample within 20 dB of the maximum, then lands later than the first
arrival. Give it as well when you compare with values another program counted
from a start of its own. In the gallery of the
[St. Nicholas Chapel of Aachen Cathedral](https://doi.org/10.5281/zenodo.20428705),
the published fractions of three positions are counted from an arrival that the
distance published with them puts 14 ms to 19 ms after the start the library
finds. From that arrival the library reads
all 14 third octaves from 250 Hz to 5 kHz within one just-noticeable
difference, over 8 to 28 degrees of the direction the null points. From its own
start no direction does, and three or four bands stay beyond.

**The windows are cut before the filter.** The 5 ms, the 80 ms and the split
between early and late are taken on the broadband responses, counted from
that one time zero, and each window is filtered alone and integrated with
all of its ring-down, as ISO 3382-1 A.3.4 asks. Cut after the filter, the
ringing of the direct sound, tens of milliseconds long in a low band, is
counted as lateral energy. On 20 synthetic pairs of responses the cosine
fraction $J_\mathrm{LFC}$ reads between 0.14 and 0.15 in every octave from
125 Hz to 4 kHz; split after the filter, as phonometry did up to 4.1.0, it
read 0.22 at 125 Hz and 0.19 at 250 Hz, which is 0.08 and 0.05 more against
a just-noticeable difference of 0.05.

**A band that holds little reads nothing.** Each cut of a window puts a step into
every band, and where a band holds little beside the rest of the response, as
above a source that plays no high frequencies, that step is most of what the
filter delivers. $J_\mathrm{LF}$, $J_\mathrm{LFC}$ and $L_J$ are NaN in a band
where the cuts of one of their windows deliver more than half of what the band
holds of the response the window is cut from, and so is the interaural
coefficient of [section 4](#4-two-ears-one-coefficient)
where those of either ear do. Three windows count for $J_\mathrm{LFC}$: the product of
its numerator is taken between two responses cut from 5 ms to 80 ms, and its
denominator runs from 0 to 80 ms. An `AuditoriumWarning` names the band, the response
and the cut. The
[room acoustics guide](room-acoustics.md) shows how the share is
measured and what it does not tell.

A response gated or faded after its decay keeps these fractions. In 12
synthetic pairs of decays of 0.5 s, 1 s and 2 s over a noise 35 dB down,
lowered by 40 dB at 0.6 s, at once or little by little to the end of the
record, $J_\mathrm{LF}$ moves by 0.0005 at most, $J_\mathrm{LFC}$ and the
coefficient of two ears up to 80 ms by 0.0001, and the coefficient up to 1 s by
0.005. What a gate takes from a record shows in its decay times and levels
([what one record cannot tell](room-acoustics.md#what-one-record-cannot-tell)).

## 2. The modulus that a text layer deletes

Equation (A.15) prints a modulus around $p_\mathrm{L}(t) \cdot p(t)$. It is easy to
lose, because `pdftotext` renders the same numerator without it, and losing
it inverts the meaning of the quantity: a figure-of-eight microphone
responds with opposite sign to the two sides, so two mirror-image
reflections cancel to **exactly zero** instead of adding.

```python
import numpy as np
from phonometry import room

fs = 48000
n = int(0.3 * fs)
omni, lateral = np.zeros(n), np.zeros(n)
omni[100] = 1.0
for time, side in ((0.020, +1.0), (0.030, -1.0)):
    omni[100 + int(time * fs)] = 0.5
    lateral[100 + int(time * fs)] = side * 0.5 * np.cos(np.deg2rad(45.0))

result = room.early_lateral_energy_fraction(
    omni, lateral, fs, weighting="cosine", limits=None
)
print(result.energy_fraction.round(4))      # [0.2357], twice one reflection

signed = (0.25 * np.cos(np.deg2rad(45.0)) - 0.25 * np.cos(np.deg2rad(45.0))) / 1.5
print(round(signed, 12))                    # 0.0, the misreading
```

Two rooms, one with mirror-image reflections from both sides and one with
no lateral reflections at all, would come out identical and zero. The
library reads the page.

**Noise in the windows.** Both windows of $J_\mathrm{LF}$ are closed, 75 ms
and 80 ms long, so stationary noise enters both and mostly cancels in the
ratio. Where both responses are seen to meet their noise in a band, the mean
noise power of each is taken out of its own window: with noise 50 dB under
the direct sound, the fraction of the 4 kHz octave read 0.0044 high in the
mean of 12 records and reads 0.0004 high. $J_\mathrm{LFC}$ is a sum of
products of two pressures, not of powers, and nothing is taken out of it.
A band with no decay line has its noise taken out where its record shows it
lies in it, by the test
[`room_parameters`](room-acoustics.md#how-much-decay-range-the-noise-floor-allows)
applies. Where the noise moves $J_\mathrm{LF}$ by more than its 0.05 just
noticeable difference (ISO 3382-1:2009, Table A.1), an `AuditoriumWarning` says
whether it was taken out of both windows, was told in one record only and left in
both, or, with the cosine weighting, could not be taken out. With that weighting
it is said too where the noise moves $J_\mathrm{LFC}$ that much and
$J_\mathrm{LF}$ less, as noise does that holds the same share of two responses in
proportion: the sum of their products falls and the ratio of their energies stays.
A band with no line whose record cannot tell the level it ends at from background
noise is left as it is, and where that level, were it noise, would move
$J_\mathrm{LF}$ by more than 0.05, a warning says so. Each of these cases is said
apart, of the lowest band it holds for. A record that ends above the background it
holds before the direct sound ends in sound, and nothing is said of its end. Nor
is anything said of a sound that comes in within the 80 ms, which is read as the
response: a decay of $T$ = 0.1 s with a sound under 400 Hz held from 50 ms on, as
loud in both responses, reads $J_\mathrm{LF}$ 0.68 in the 125 Hz octave, for the
0.04 of the decay. With noise 7 dB under the start of a 1 s decay, all six records
tried are warned of, with or without 50 ms before the direct sound (their worst
band 3.5 and 5.2 times that difference off); with the noise 25 dB, 40 dB or 60 dB
under, none is, and no band of any is more than 0.4 times off. Every window is
counted from the start of the direct sound of the omnidirectional response, and an
`AuditoriumWarning` says when that start could not be told from the background,
the peak standing less than 35 dB above what precedes it. `onset_time_s` then
gives it, in seconds from the first sample of that response, and nothing is
searched for or warned about.

## 3. Envelopment: the level of what arrives late

$J_\mathrm{LF}$ is a fraction, so a gain common to its two responses cancels.
The late lateral sound level of Equation (A.16) is a level, and in it nothing
does: it is the lateral energy after the early window against the free-field
reference at 10 m, the same reference the sound strength uses.

$$
L_J = 10 \lg \frac{\int_{0.080}^{\infty} p_\mathrm{L}^2(t)\ \mathrm{d}t}
                  {\int_{0}^{\infty} p_{10}^2(t)\ \mathrm{d}t}\ \text{dB}.
$$

The upper limit is infinity, and the treatment is the one the
[sound strength](sound-strength.md) gets: the late integral is
truncated where the fitted decay of the figure-of-eight response meets its
noise floor, and the tail it cut is compensated with the fitted rate
(ISO 3382-1 5.3.3), so the level does not grow with the length of the
recording. A band read as one decay and truncated less than 15 dB under its
energy is given no tail, as in $G$, and its level is that of the samples it holds. A band of the figure-of-eight response shown to hold a later sound,
with a decay line or without one, is read as the record cut before it, and any
other band that shows no decay is asked what it ends at, as a band of $G$ is. NaN
stands where the noise, or that sound, is all there is after 80 ms.

Equation (A.17) averages it over the 125 Hz, 250 Hz, 500 Hz and 1 kHz
octave bands with a factor of 0.25, which is one quarter, so it is an
energy **mean**:

$$
L_{J,\mathrm{avg}} = 10 \lg \left[ 0.25
                     \sum_{i=1}^{4} 10^{L_{J_i}/10} \right]\ \text{dB}.
$$

Footnote a of Table A.1 makes this the one exception in the whole table:
every other quantity in it is averaged arithmetically over its bands, and
only $L_J$ is averaged over energy. The two are not close when the bands
disagree.

```python
import numpy as np
from phonometry import room

print(round(room.late_lateral_average([-8.0] * 4), 4))     # -8.0, unchanged
print(round(room.late_lateral_average([0.0, 0.0, 0.0, 6.0206]), 4))   # 2.4304

bands = [-14.0, -8.0, -5.0, 1.0]
print(round(room.late_lateral_average(bands), 4))          # -3.5324, energy
print(round(float(np.mean(bands)), 4))                     # -6.5, arithmetic
```

Nearly 3 dB apart, and Table A.1 does not print a just-noticeable
difference for $L_J$ at all: it says "Not known".

## 4. Two ears, one coefficient

Annex B measures the same aspect with a dummy head. Equation (B.1) is the
normalised cross correlation of the two ear responses,

$$
\mathrm{IACF}_{t_1,t_2}(\tau) =
    \frac{\int_{t_1}^{t_2} p_\mathrm{l}(t)\, p_\mathrm{r}(t + \tau)\ \mathrm{d}t}
         {\sqrt{\int_{t_1}^{t_2} p_\mathrm{l}^2(t)\ \mathrm{d}t
                \int_{t_1}^{t_2} p_\mathrm{r}^2(t)\ \mathrm{d}t}},
$$

and Equation (B.2) takes its largest magnitude within a millisecond of
coincidence, which is about the interaural delay of a head:

$$
\mathrm{IACC}_{t_1,t_2} = \max \left| \mathrm{IACF}_{t_1,t_2} \right|
    \quad \text{for } -1\ \text{ms} < \tau < +1\ \text{ms}.
$$

**Both the square root and the modulus are printed, and both are lost by a
text layer.** The root is what bounds the function by one; without it the
result is not a correlation at all and scales with the gain of either ear.
The modulus is what makes two anti-phase ears score 1: they are as
dissimilar as two signals can be in sign alone, and 0 would be the wrong
answer for them.

```python
import numpy as np
from phonometry import room

fs = 48000
t = np.arange(int(1.5 * fs)) / fs
rng = np.random.default_rng(3382)
ear = rng.standard_normal(t.size) * np.exp(-3.0 * np.log(10.0) * t / 2.0)

print(room.interaural_cross_correlation(ear, ear, fs, limits=None).coefficient)
# [1.]  the square root is what makes this exactly one
print(room.interaural_cross_correlation(-ear, ear, fs, limits=None).coefficient)
# [1.]  the modulus is what makes this one and not zero

delayed = np.concatenate([np.zeros(int(0.0005 * fs)), ear])[: ear.size]
found = room.interaural_cross_correlation(ear, delayed, fs, limits=None)
print(found.delay * 1000.0)                 # [0.5]  ms, the right ear lags
```

B.4 prints three windows: the general one from the direct sound to a time of
the order of the reverberation time, which is the default; the early one,
`IACC_EARLY_WINDOW_S`, from 0 to 80 ms; and the reverberant one from
`IACC_LATE_START_S` onwards. It puts the range at the 125 Hz to 4 kHz
octave bands and assumes a just-noticeable difference of 0.075.

A window with no closing time stops where the band meets its background, in the ear
that meets it first. In a band shown to hold a later sound of the record, in either
ear, it stops where the record cut before that sound does, and an `AuditoriumWarning`
says so: two ears that share nothing after the direct sound but a later one read 0.73
from 80 ms on in the 125 Hz octave with that sound in the window, and 0.23 without it.
A window with a closing time is correlated whole, a later sound inside it included, and
an `AuditoriumWarning` names the bands whose coefficient that sound moves by more than
0.075, however little it adds to the level of an ear. A window that opens after the
sound comes in holds nothing to compare with: its bands are named where the sound moves
its level in an ear by more than 1 dB. Two ears of $T$ = 0.4 s, each with a sound of
its own under 400 Hz from 0.8 s on, read 0.57 up to 1 s in the 250 Hz octave, for the
0.76 of the two decays. Nothing is said of a sound the record goes back to its
background after, of one inside the first 80 ms, or of one so loud that the band shows
no decay beside it: with those sounds 6 dB over the first 50 ms of the decay, the 125
Hz octave reads 0.13 up to 1 s, for 0.73.

**Record until the decay has met its background.** In a record that ends while the room
still decays, the level the decay line of a band meets first can be its own decay and
not its noise. Such a band is correlated to the last sample, or to where the other ear
meets its background if it does before, and its coefficient is that of the samples there
are. From the direct sound on it comes out high, for the direct sound, which reaches
both ears alike, weighs more without the rest of the reverberation: two ears of $T$ = 4
s cut 0.3 s after the direct sound read 0.82 to 0.86 in the octaves from 125 Hz to 4
kHz, for 0.77 to 0.80 in the whole response. From 80 ms on it can come out either way.

An `AuditoriumWarning` names the bands where what is missing, counted from the rate the
two ears fall at, can move the coefficient by more than 0.075. It says what can be
missing and not what is: of the octaves that lie within 0.075 of the whole response it
names about half in records cut 0.15 s after the direct sound, about one in ten in those
cut after 0.3 s and few from 0.5 s on. It can also miss a band, where strong reflections
later than 40 ms make the response fall faster than its decay does: of 73 measured pairs
of ears cut from 0.15 s to 1 s it names 72 of the 86 octaves that are more than 0.075
off, and 81 of 115 from 80 ms on.

Two kinds of cut records can still close the window on the direct sound alone, with a
coefficient near 1, and with no warning unless the other ear is shown to decay on: one
with nothing before its direct sound, where no level tells a decay from a noise, and
one cut where its decay stands less than about 10 dB over the background before the
direct sound. Both are correlated to their end where the response is shown to fall up
to there, which a short record seldom shows. Keep some background before the direct
sound, and record until the decay has met it.

A cut record can also carry a band into its noise. The response falls on by its slowest
bands, and one that decays much faster can have met its noise by then. Its window closes
there where, from that level on, it falls less than half as fast as the response and no
decay is seen in it. With few samples past that level the record does not tell a noise
from a slow decay, and no warning says so. A fast band can then be read into its noise.
In 18 synthetic pairs of ears of $T$ = 2 s or 3 s under 350 Hz and 0.15 s to 0.4 s from
700 Hz up, cut 0.15 s to 1 s after the direct sound over a noise 10 dB to 40 dB under
their reverberation, that takes 34 of 5184 octaves from 1 kHz up more than 0.075 off the
pair without noise, by up to 0.20. From 80 ms on it takes 59, by up to 0.40, and 178
more, by up to 0.81, of windows that would be NaN closed at that level. Where the
reverberation times of the bands differ that much, give the window a closing time before
the fast bands meet their noise.

The slowest bands can fail the other way. One that decays more than about twice as slowly
as the response can be closed at the level it met while it still decays, and its
coefficient is then close to 1, that of the direct sound. In 160 synthetic pairs of five
rooms whose $T$ is four to seven times as long in one octave as in another from 63 Hz to
8 kHz, cut 0.12 s to 0.6 s after the direct sound over a noise 50 dB down, that takes 8
of 6720 octaves more than 0.075 off the pair without noise, by up to 0.23, and leaves 11
as NaN from 80 ms on. A window with a closing time is not closed before it.

A broadband correlation is a spike and says very little. Measure in bands,
which is what the default does and what the right-hand panel above draws.

## 5. What the second microphone has to be

Both lateral measures need the two microphones to record one event at one
point, so the library refuses two responses of different lengths. Both need the
relative sensitivity of the two to have been calibrated in a free field, as
A.3.2 asks: a factor common to the two cancels in $J_\mathrm{LF}$, and a factor
on the figure-of-eight alone does not. It scales $J_\mathrm{LF}$ by its square
and $J_\mathrm{LFC}$ by itself, and adds its own level to $L_J$.

The 80 ms windows are the printed ones, and a response that stops before
them raises rather than shortening itself: an 80 ms integral taken over the
48 ms that were recorded is not the printed quantity, because the 32 ms that
were never recorded are missing from the numerator and from the denominator
alike, and which way the fraction then moves depends on how lateral the part
that was lost was.

**Two lobes that are not equal.** The equations take a figure-of-eight whose
two lobes differ in sign alone. In a real microphone they can differ in gain
too, and a reflection is then weighted by the side it comes from. In a lecture
hall, Vigeant, Giacomoni and Scherma (2013) turned eight figure-of-eight
microphones through 180 degrees with the null still on the source:
$J_\mathrm{LF}$ moved by 0.02 on average and by 0.08 at one position of one of
them, where Table A.1 gives 0.05 as the just noticeable difference. The free
field shows it before the hall does: A.3.2 calibrates the figure-of-eight in the
direction of its maximum sensitivity, and it has two.

Measure the response in the two orientations and average. With gains of $1 + \delta$
and $1 - \delta$ on the two lobes, turning the microphone swaps them. Where no sound
of one side overlaps in time with one of the other, the mean of the two fractions
holds the lateral energy times $1 + \delta^2$ in $J_\mathrm{LF}$ and as it is in
$J_\mathrm{LFC}$. The error of one orientation is then of the order of $2\delta$ and
of $\delta$, and largest where all the lateral energy comes from one side:

```python
import numpy as np
from phonometry import room

fs = 48000
delta = 0.2                                  # lobes 20 lg(1.2 / 0.8) = 3.5 dB apart
n = int(0.3 * fs)
omni, lobe = np.zeros(n), np.zeros(n)
omni[100] = 1.0
omni[100 + int(0.020 * fs)] = 0.5            # one reflection, on the axis of one lobe
lobe[100 + int(0.020 * fs)] = 0.5

for weighting in ("squared", "cosine"):
    front, back, true = (
        room.early_lateral_energy_fraction(
            omni, gain * lobe, fs, weighting=weighting, limits=None
        ).energy_fraction[0]
        for gain in (1.0 + delta, -(1.0 - delta), 1.0)
    )
    print([round(float(v / true - 1.0), 3) for v in (front, back, (front + back) / 2.0)])
# [0.44, -0.36, 0.04]: J_LF in each orientation and in the mean, delta squared high
# [0.2, -0.2, 0.0]: J_LFC
```

Sounds that reach the microphone from both sides at once can cancel in the
figure-of-eight, and what the unequal lobes add does not cancel with them. If the
two sides record $a$ and $b$ on equal lobes, the figure-of-eight should give $a - b$,
and it gives $(a - b) + \delta (a + b)$ in one orientation and, but for its sign,
$(a - b) - \delta (a + b)$ in the other. The mean of $J_\mathrm{LF}$ then keeps
$\delta^2 (a + b)^2$ on top of the lateral energy $(a - b)^2$, and the mean of
$J_\mathrm{LFC}$ is its value or more, never less. A seat on the axis of a hall is
such a case, because the reflections of the two side walls reach it together: at
0.50 and 0.45 of the direct sound, on the axes of the lobes above, the mean of
$J_\mathrm{LFC}$ is 0.095 where equal lobes read 0.025, and that of $J_\mathrm{LF}$
0.020 where they read 0.001. A band filter lengthens every reflection and widens the
overlap: with 0.5 and 0.4 of the direct sound 0.3 ms apart, the mean of
$J_\mathrm{LFC}$ in the 125 Hz octave is 0.091 where equal lobes read 0.056. In a
diffuse decay the two sides add as often as they cancel, and $J_\mathrm{LF}$ and the
energy of $L_J$ stay $\delta^2$ high on average; $J_\mathrm{LFC}$ reads 4 % high
with these lobes and independent noise from each side.

$L_J$ is a level, so average its energies and not its decibels: $10 \lg$ of the
mean of $10^{L_J/10}$, 0.17 dB high in this example where one orientation reads
1.6 dB high and the other 1.9 dB low. The mean takes out what the turn changes
and nothing else. The gain the calibration gives the figure-of-eight has to be
the mean of its two lobes, or the error of that gain stays in, and so does what
separates one microphone from another. ISO 3382-1 prints no such mean, and the
library does not take it for you: it cannot tell from one response that the
lobes differ. The turn has to be made in the hall. Changing the sign of a
response already recorded, or steering a B-format dipole the other way, leaves
both measures as they were.

**From a B-format recording.** A first-order Ambisonic microphone records
both responses at once, at the gains of its convention. The functions of this
page take the pressure at unit gain and a figure-of-eight of unit gain on its
axis, the sensitivities A.3.2 calibrates, so the channels are brought to them
first:

| Convention | W | X, Y, Z | Pressure | Unit dipoles | $J_\mathrm{LF}$, $J_\mathrm{LFC}$ as recorded |
| --- | --- | --- | --- | --- | --- |
| FuMa (`.amb`) | 3 dB down, $p/\sqrt{2}$ | unit gain | $\sqrt{2}\,W$ | X, Y, Z | twice, $\sqrt{2}$ times |
| SN3D (AmbiX, channels W, Y, Z, X) | unit gain | unit gain | W | X, Y, Z | right |
| N3D | unit gain | $\sqrt{3}$ | W | X, Y, Z over $\sqrt{3}$ | three times, $\sqrt{3}$ times |

A gain common to the four channels, a calibration of the whole record, leaves
these ratios as they are. The figure-of-eight then has to be steered: Y alone
is the dipole whose null points along X, and it hears a source off that axis
with a gain of $\sin\theta$. With the source at azimuth $\theta$, counted
from X towards Y, the dipole of the horizontal plane whose null points at it
is $-\sin\theta\,X + \cos\theta\,Y$, and $\theta$ can be read from the
direct sound itself, as the direction its first millisecond arrives from,
read from the products of W with X and Y (the acoustic intensity points the
other way). That millisecond is counted from the same start as the windows: the
one you give as `onset_time_s`, if you give one. The same gains carry over to
the levels: FuMa W passed to `sound_strength` reads G 3.01 dB low, and N3D
dipoles passed to `late_lateral_sound_level` read $L_J$ 4.77 dB high,
$10 \lg 3$.

```python
# `np`, `fs` and `room` come from the first block. A FuMa record of a source
# 30 degrees to the left of X and one reflection from 100 degrees, 12 ms later.
n = int(0.3 * fs)
w, x, y = np.zeros(n), np.zeros(n), np.zeros(n)
for azimuth, pressure, delay in ((30.0, 1.0, 0.0), (100.0, 0.6, 0.012)):
    k = 100 + int(delay * fs)
    w[k] += pressure / np.sqrt(2.0)                # FuMa records W 3 dB down
    x[k] += pressure * np.cos(np.deg2rad(azimuth))
    y[k] += pressure * np.sin(np.deg2rad(azimuth))

pressure_ir = np.sqrt(2.0) * w
first = slice(100, 100 + fs // 1000)               # the first millisecond of the direct sound
theta = np.arctan2(np.sum(w[first] * y[first]), np.sum(w[first] * x[first]))
steered = -np.sin(theta) * x + np.cos(theta) * y   # null on the source
right = room.early_lateral_energy_fraction(pressure_ir, steered, fs, limits=None)
as_recorded = room.early_lateral_energy_fraction(w, y, fs, limits=None)
print(right.energy_fraction.round(4))        # [0.2337]  = 0.36 cos^2(20) / 1.36
print(as_recorded.energy_fraction.round(4))  # [0.5134]  = 2 x 0.36 sin^2(100) / 1.36
```

## What this guide covers

- **Covered.** The spatial measures of ISO 3382-1:2009: the early lateral energy fraction of
  Equation (A.14) and its cosine-weighted variant of Equation (A.15), with the
  modulus the second prints; the late lateral sound level of Equation (A.16)
  against the free-field reference at 10 m, and its energy average over four
  octave bands of Equation (A.17); and the normalised interaural cross
  correlation function of Equation (B.1) with the coefficient of Equation (B.2),
  with the square root and the modulus both prints, over any of the three time
  windows B.4 names.

- **Not covered yet.** The equipment and the geometry the measurement asks for: the dummy-head
  geometry of B.3, the source directivity limits of Table 1, the stage support
  of Annex C, and the measurement uncertainty of Clause 7.

## See also

- [Sound Strength G](sound-strength.md): the other
  quantity of Annex A that needs a calibrated source and the same free-field
  reference.
- [Room Acoustic Parameters](room-acoustics.md): the
  decay times and energy ratios one microphone is enough for.
- [Measuring the Room Impulse Response](room-impulse-response.md):
  the ISO 18233 acquisition of the responses this page pairs up.
- [Image Sources and the Steady-State Field](room-image-sources.md):
  where the early reflections this page weighs come from.
- [Conformance report](../../CONFORMANCE.md):
  the closed-form reflection geometries the lateral measures and the
  interaural correlation are validated against.
- API reference: [`room.auditorium`](https://phonometry.dev/reference/api/rooms/auditorium/).

## References

- **Barron, M., & Marshall, A. H. (1981).** Spatial impression due to early lateral reflections in concert halls: The derivation of a physical measure. *Journal of Sound and Vibration*, *77*(2), 211-232. <https://doi.org/10.1016/S0022-460X(81)80020-X>
  Where the early lateral energy fraction comes from, and the subjective experiments that fixed its 80 ms window.
- **Bradley, J. S., & Soulodre, G. A. (1995).** Objective measures of listener envelopment. *The Journal of the Acoustical Society of America*, *98*(5), 2590-2597. <https://doi.org/10.1121/1.413225>
  The experiments behind the late lateral sound level and its 80 ms boundary.
- **Hidaka, T., Beranek, L. L., & Okano, T. (1995).** Interaural cross-correlation, lateral fraction, and low- and high-frequency sound levels as measures of acoustical quality in concert halls. *The Journal of the Acoustical Society of America*, *98*(2), 988-1007. <https://doi.org/10.1121/1.414451>
  The comparison of the interaural coefficient with the lateral fraction that Annex B's time windows follow.
- **International Organization for Standardization. (2009).** [*Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces*](https://www.iso.org/standard/40979.html) (ISO 3382-1:2009).
  A.2.4, A.2.5 and Annex B: the lateral energy measures, the late lateral sound level and the interaural cross correlation coefficient.
- **Vigeant, M. C., Giacomoni, C. B., & Scherma, A. C. (2013).** Repeatability of spatial measures using figure-of-eight microphones. *Applied Acoustics*, *74*(9), 1076-1084. <https://doi.org/10.1016/j.apacoust.2013.02.002>
  What turning a figure-of-eight microphone through 180 degrees, and changing it for another, moves in the two lateral measures of a lecture hall.
- **Zerwas, M., & Kayku, S. (2026).** [*Room acoustic measurement and decay analysis data of the St. Nicholas Chapel, Aachen Cathedral*](https://zenodo.org/records/20428705) \[Data set\]. Zenodo. <https://doi.org/10.5281/zenodo.20428705>
  The B-format responses of the chapel's gallery and the lateral fractions its authors published, read from the start they were counted from and from the one the library finds.
