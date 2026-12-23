# The windows of the game

One look for every window: Tibia's stone, one shade darker, drawn by `data/styles/10-windows.otui`,
`10-buttons.otui` and `50-breves.otui`. A window picks names from here; it brings no frame, colour,
font or button of its own. (The boxes over the map are another kit, `60-hud.otui`: see `AGENTS.md`.
The site has its own `DESIGN.md`, in the server repository.)

| Part | Style | Look |
|---|---|---|
| Window | `MythosWindow` | 27 px title bar, title centred, padding 16 (36 on top) |
| Sizes | `MythosWindowSmall`, `Medium`, `Large` | 420 wide and as tall as it needs, 780x580, 960x660. A page of a door (its strip adds 44 px) takes `MythosHubWindowMedium` or `Large`, which come out the same size. Nothing is taller or wider than the large one: it is what a 1024x700 screen holds |
| Foot | `MythosFootLine`, `MythosCloseButton` | a line, then Close at the bottom right, 86x20. The window's action goes to its left, 8 px apart. No X in the title bar |
| Button | `MythosButton` | 86x20, Verdana 11; wider only for a longer word (text + 20). Lighter under the mouse, dark and sunken when pressed, faded when disabled |
| The action | `MythosPrimaryButton` | the same in lighter stone, white words. One per window: what it is for |
| Cannot be undone | `MythosDangerButton` | the same with red words: delete, give up, clear all |
| With a picture | `MythosKitGoldButton28`, `MythosKitButton28` | 28 px, primary and normal |
| Tabs | `MythosTab` | 22 px; the open one is dark, sunken, with white words. `MythosWordTab` is as wide as its word, for filters |
| Panel | `BrevesSection`, `BrevesPanelBox` | with its caption in the strip on top, and without |
| List | `BrevesList`, `BrevesRow`, `BrevesHeader` | dark and sunken; a row lights under the mouse, the chosen one stays lighter. `TextList` looks the same |
| Fields | `MythosTextEdit`, `MythosComboBox`, `MythosScrollBar`, `CheckBox` | 20 px tall; the hint in the field, not beside it |
| Confirmation | `displayGeneralBox` | the frame and the buttons above |

- Gaps: 4 inside a row, 8 between buttons, 12 between the parts, 16 around the window.
- Words: `#dfdfdf` titles and buttons, `#c0c0c0` text, `#909090` captions, `#ffffff` the chosen thing.
  Colour says a state: `#60f860` good, `#f7a55f` wait, `#f75f5f` bad. Rarity, elements and tiers keep theirs.
- Old names (`Window`, `Button`, `QtButton`, `TextEdit`, `ComboBox`, `StoreButton`, `StoreWindow`) draw the
  same frame and buttons, for Tibia's own windows. New windows use the names above.
- The buttons' art is `data/images/ui/kit_buttons.png`, drawn by `tools/ui-redesign/kit_buttons.py`.
- Check a window at 1280x800 and 1024x700, in Portuguese: no word cut, nothing off the screen.
