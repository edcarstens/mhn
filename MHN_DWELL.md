# MHN Dwell and Hand Cycles

## Status

This document records a design model for describing catch and throw timing
around an MHN pattern. It is conceptual; the calculator does not yet implement
dwell windows or hand-cycle metadata.

## Keep the pattern and its timing distinct

An MHN matrix describes nominal throw events and their destinations. It does
not, by itself, specify the exact time at which a ball is caught or thrown
relative to those nominal beats, or how long the ball remains in a hand.

Keep the MHN matrix as the pattern's mathematical description. Treat rhythm,
hand assignment, and dwell as separate timing and interpretation data. In
particular, do not unconditionally replace matrix zeros with throws or holds:
a zero means there is no throw from that matrix position, but a hand may still
catch an incoming ball there and hold it until a later throw.

## Hand cycles

A row may represent a repeating cycle involving any number of physical hands.
Alternating right and left hands is common, but is only one example. A single
hand is a cycle of length one. Passing patterns may use a longer cycle spanning
multiple jugglers and hands.

For example, the five-juggler hand sequence described in [MHN.md](./MHN.md)
has ten phases:

```text
A0R, A2L, A4R, A1L, A3R, A0L, A2R, A4L, A1R, A3L
```

Conceptually, a row's hand-cycle metadata names the physical hand associated
with each phase. On the repeating timeline, the phase at a beat is determined
by the beat's position in that cycle, including its configured starting phase.
The source hand for a throw is selected from its source row and source beat;
the receiving hand is selected from its destination row and landing beat.

When a pattern period and hand-cycle length differ, hand assignments must be
computed on the combined repeating timeline. Do not assume that a pattern
repeats with the same physical hand assignment after one MHN period.

## Dwell window

A `dwell_window` is a pair of real-valued offsets:

```text
[dwell_catch, dwell_throw]
```

The offsets are measured in beats relative to the nominal catch and nominal
next throw for a ball in a particular physical hand:

```text
actual_catch = nominal_catch + dwell_catch
actual_throw = nominal_throw + dwell_throw
dwell_duration = actual_throw - actual_catch
```

For example, `[0, 0.25]` means the catch occurs on its nominal beat and the
next throw occurs a quarter beat after its nominal beat. `[0, 1.25]` allows
the throw to occur more than one beat after its nominal time. Such a value can
be appropriate when the hand cycle and intervening no-throw beats leave that
hand available.

`[-0.5, 0.0]` means the catch occurs half a beat before its nominal beat and
the next throw occurs on its nominal beat. If catches must align exactly with
a rhythm, use `dwell_catch = 0`; a negative catch offset is only appropriate
when the rhythm allows an early catch.

There is no general lower bound of `-1` for `dwell_catch`. For example,
`[-1.25, 0.0]` places the catch 1.25 beats before its nominal beat. This can
be possible if no incompatible catch arrives to that same physical hand during
the relevant interval, including at the previous beat. Whether it is possible
depends on the actual event schedule and hand cycle, not just on the numeric
offset. Other same-hand throws and available hand capacity must also be
considered.

The two offsets are independent; the dwell duration is their effect together
with the time between the nominal catch and next-throw beats. For a physical
hold, the resulting dwell duration must not be negative.

A dwell window belongs to a ball's catch-to-next-throw interval, associated
with the physical hand that catches and later throws that ball. It should not
be inferred from a throw-height alone or attached to every zero in a row.

## Relationship to rhythm and no-throws

Rhythm specifies which catch and throw times are desired or allowed. A catch
is an event even when the matrix position at that beat contains no throw: the
ball may have arrived from an earlier throw. A no-throw position therefore
does not necessarily mean that the hand is idle, nor does it mean that the
ball is not caught.

Dwell timing can extend across one or more no-throw positions for the same
physical hand. The hand cycle identifies which events use the same hand, and
the dwell window describes the timing between that hand catching and throwing
the ball. The matrix remains unchanged; any alternative notation derived from
the dwell interpretation is a separate result.

For example, consider the siteswap `[6,3,0]` and a dwell window for the ball
from the `6` throw that extends across a later no-throw interval for the same
hand. This may admit an interpretation resembling `[2,3,4]`, with the `2`
understood as a hold. This is an interpretation to derive and validate, not a
rule that replaces every `0` with `2`. The exact relationship depends on the
hand cycle, timing, and validity of the resulting pattern.

## Validation considerations

Any future dwell-aware analysis should evaluate events on the repeating
timeline and account for:

- The selected row's hand cycle and starting phase.
- The physical hand at each source, catch, and next-throw event.
- Rhythm constraints on catch and throw times.
- Non-negative dwell duration for a physical hold.
- Other catches and throws involving the same hand.
- The hand's capacity and any multiplex constraints.
- Pattern validity and object arrivals if deriving an alternative notation.

An alternative representation such as `[2,3,4]` should only be reported when
its hand assignments, arrivals, timing, and pattern validity have been
verified. Dwell analysis must not change the underlying MHN or silently turn
no-throws into throws.

## Conceptual separation

```text
MHN matrix   -> nominal throws and destinations
Rhythm       -> desired or allowed catch/throw timing
Hand cycle   -> physical hand assigned to each row phase
Dwell window -> catch-to-next-throw timing for a ball in a hand
Alternative  -> optional, validated notation derived from that timing
```
