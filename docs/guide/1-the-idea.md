# 1. The idea

## Two projects, one set of code

```mermaid
flowchart TB
    CORE["Shared core<br/>one pipeline for real and simulated sessions"]
    A["<b>Project A</b><br/>Measure the error of a real eye tracker,<br/>swapping one part at a time<br/>→ an <b>error budget</b>"]
    B["<b>Project B</b><br/>Make a simulation go wrong in the same way<br/>as the real tracker<br/>→ a <b>list of what must be wrong</b>, with sizes"]
    CORE --> A
    CORE --> B
    A -- "real errors to match" --> B
```

- **Project A** asks: *where does the error come from?* Swap one part (pupil detector, eye model, depth method, a correction on or off) and see how the error changes.
- **Project B** asks: *what has to be wrong inside a simulation before it is as wrong as a real eye tracker, and wrong in the same shape?* Simulations usually come out perfect; real trackers don't.

## What "error" means here

```mermaid
flowchart LR
    T["the target<br/>(a dot on a tag)"] --- E{{"error =<br/>the angle between them,<br/>seen from the scene camera"}} --- G["where the tracker<br/>says the eye looks"]
```

One number per target, in degrees. The subject looks at a known dot, so the right answer is known. 1° is about a thumbnail's width at arm's length.

## Where error can come from

The list Project B works towards (from [OVERVIEW.md](../../OVERVIEW.md)). Each has its own *shape*: how it changes with distance or with where you look.

| What is wrong | Typical size | Its shape |
|---|---|---|
| eyeball centre in the wrong place | ~1 mm | shrinks with distance |
| kappa (the eye's personal aim offset) wrong | ~0.5° | the same at every distance |
| the cornea's bending of light mismodelled | ~0.5–1° | grows towards the edges |
| a camera not quite where you think | mm, degrees | part of each of the above |
| lens distortion not corrected | pixels | grows towards the image edge |
| pupil detection noisy, eyelids | sub-pixel | random, but not evenly |
| the wrong depth (parallax) | 4–6° here | zero at 1 m, grows beyond ([page 2](2-the-rig.md#parallax)) |

The shapes are the point: a measured curve of error against distance can then be read as "this much from here, this much from there".
