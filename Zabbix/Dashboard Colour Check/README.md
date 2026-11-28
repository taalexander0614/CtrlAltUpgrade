# Dashboard colour check

A small Python script that checks dashboard colours against **every** theme background at once, using the WCAG 2.1 contrast formula.

Zabbix stores one hex value per widget setting (graph line, bar, honeycomb fill, threshold) and uses that same value on the light and the dark theme. A colour that passes on white can vanish on a dark card, and the other way round. This script lists each colour against each background so you can see which pairs fail before you put them on a dashboard.

Write-up: [One colour, two themes: Zabbix dashboards that work in light and dark](https://www.ctrlaltupgrade.com/blog/zabbix-dashboards-both-themes/).

## What you need
- Python 3 (standard library only)
- The background colours of your themes (card, page ground, dark card) and the colours you plan to use

## Use
1. Open `check_colours.py` and edit the `CONFIG` block:
   - `GROUNDS`: every background a widget can sit on.
   - `GRAPHICS`: graph lines, bars and fills drawn straight on a ground (checked for 3:1, WCAG 1.4.11).
   - `FILLS` and `LABEL_COLOUR`: cells that carry a text label, checked against the label colour for 4.5:1.
2. Run it:
   ```
   python3 check_colours.py
   ```
3. Any pair under the minimum is marked `FAIL`. The exit code is 1 if anything fails, so it can run in CI.

The colours in the CONFIG block are examples. Replace them with your own.

## Notes
- Contrast is only part of the job. Status should also carry a word or a number, never colour alone (WCAG 1.4.1).
- This checks the colours you set. It doesn't check what the tool draws by itself (theme label colours, auto-generated series shades, axis labels), so still look at the dashboard in both themes and run an automated scan.
