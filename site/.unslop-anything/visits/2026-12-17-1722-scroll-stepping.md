# Visit: scroll pacing in the walkthrough (2026-12-17 17:22)

Scope: the scroll from the intro into the tour and the room-to-room walk, on a laptop (wheel, trackpad) and a phone (two-finger swipe on the 360 view, one-finger swipe elsewhere).

**Score: 8.8 / 10** (before this change: 6.4 for this scope).

## What the owner reported
- A slight scroll ran the walk all the way to the last room.
- Scrolling felt laggy on phone and laptop.

## Causes found
1. **Momentum carried through rooms.** Each room was 1.5 screens of free scroll. A trackpad flick or a phone swipe covers several screens. The walk then followed at walking pace, or cut straight to a far room once the scroll was more than two rooms ahead.
2. **Stacked delays.** The page smoothing trailed the wheel by 1.1 s. The intro film added another 0.6 s on top. Snapping waited 0.2 s after the scroll stopped and then took 0.8 to 2 s. The walk itself takes 2.6 s or more per room. Together the camera seemed to answer late and keep moving after the hand had stopped.

## Changes
- **One gesture, one room.** Inside the tour the page no longer free-scrolls. The smooth scroller is paused there. Each wheel turn, trackpad swipe, phone swipe or Page Down / Space is one step to the next room. Page Up / Shift+Space or an upward gesture is one step back. A gesture ends after a 200 ms pause in wheel events, so trackpad momentum counts as the same gesture.
- **The other way turns back.** A gesture in the opposite direction mid-walk walks back to the room you left. More gestures in the same direction are ignored until you arrive.
- **The intro hands over cleanly.** Arriving from the intro stops the scroll at the living room, whatever the momentum. An upward gesture in the living room hands back to the intro.
- **Less trailing.** Page smoothing went from 1.1 s to 0.7 s (phone 0.12 s to 0.1 s). The intro film's extra lag went from 0.6 s to 0.25 s. The snapping was removed; nothing needs it now.
- **Phone two-finger swipe** on the 360 view now steps a room instead of scrolling pixels.
- **Resizing mid-walk** (fullscreen on a TV, a phone turning) settles on the nearest room, and the next gesture still walks on.
- **Contact dialog and end card** keep their own scrolling: a wheel turn or swipe inside them no longer walks rooms behind them.
- **End card on a phone held sideways** was taller than the screen (this was already the case before today). It now fits and scrolls inside itself.
- **Presentation clickers** send Page Down and Page Up, so a clicker walks the route on a TV.

## Measured
| Check | Result |
|---|---|
| 50 real wheel ticks from the top of the page (app browser) | Stopped at the living room |
| One 10-tick real wheel scroll in the tour | Exactly one room (living → dining) |
| Simulated hard trackpad flick, 1.2 s of momentum | Exactly one room |
| Reverse mid-walk | Walked back to the room it left |
| Up in the living room | Back into the intro, smoother running again |
| Wheel to first camera movement | about 60 ms (was over 1 s of trailing) |
| Laptop frames during one walk (Chrome, 165 Hz) | every frame 6.1 ms, none dropped |
| Resize in the middle of a walk | Settled on a room; the next gesture walked on |
| Wheel inside the open Contact dialog | No walking |
| End card, phone on its side (844 × 390) | Fits on screen, scrolls inside |
| Phone size, CPU at 4× slower | median 18 ms, worst 48 ms, no frame over 50 ms |
| Phone two-finger and one-finger swipes (simulated) | one room each |

## Still open
- **Not checked on a real iPhone or Android phone.** The swipes were simulated in Chrome. Real touch and Safari need a check at the phone link.
- Reloading the page mid-tour returns to the living room instead of the room you were in. This case is rare in a meeting.
- A one-finger swipe on the 360 view still looks around, by design. Walking on a phone uses two fingers, a swipe outside the view, or Next.
- The intro still uses smoothing (0.7 s). If it still feels slow there, it can go lower.
- Phone on its side, end card: Contact in the header sits over the card's top corner, and "134 m²" wraps onto two lines. Both are minor and were there before today.

## Scores
| Area | Before | After |
|---|---|---|
| Control matches intent | 4 | 9 |
| Responsiveness | 6 | 9 |
| Predictability (where you end up) | 5 | 9 |
| Smoothness (frames) | 8.5 | 8.5 |
| Phone gestures | 7 | 8.5 (simulated only) |
