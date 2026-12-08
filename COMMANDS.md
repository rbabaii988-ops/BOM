# Command bar reference

Commands are plain text, **without a slash**. Click the command bar or focus it with Tab; type a command and press Enter. The line above the bar shows context-sensitive instructions and, for project IDs and part dimensions, a preview of what was typed. Suggestions are shown as you type; the Right Arrow can accept a suggestion. The preview does not change data or calculate a weight.

## Projects

```text
pr                 list projects
projects           list projects
pr n               open the new-project form; creation opens its parts list
pr open            open the project selector
pr 1 s             open/start project with ID 1 and show its parts
pr 1 stop          stop project 1
pr 1 del           ask for confirmation to remove project 1
pr 1 reset         ask for confirmation to remove project 1's parts
```

The number is an example: use the ID returned by `pr`. The app shows the target name in the preview and confirmation. Removing a project or resetting it is never performed until you confirm. Open a project before working with parts or reports.

## Parts and other tools

```text
parts              list parts in the open project
part -l            list parts
parts ST37         search parts
part add           open the add-part form
part edit          select and edit a part
part del           select a part and confirm removal
import             preview and import CSV/XLSX
unit mm            set the open project's dimension unit to mm
unit m             set the unit to metres
types              list section types
section list       list section types
section add        define a custom section
material list      list materials
material add       add a material
material edit      edit a catalogue entry
material del       remove a catalogue entry
density list       list densities
density add        add a density
density edit       edit a density
density del        remove a density
weight list        list weight records
weight add         add a weight record
weight edit        edit a weight record
weight del         remove a weight record
price list         list prices
price add          add a price
price edit         edit a price
price del          remove a price
stock list         list stock sizes
stock add          add a stock size
stock edit         edit a stock size
stock enable       enable stock size
stock disable      disable stock size
stock del          remove stock size
stock select       choose procurement alternatives
calc               calculate required material
proc               calculate procurement
report             display the report
export             open export and exception review
iso                list the historical ISO reference catalogue
backup             open backup form
restore            open restore form
sync               rebuild project JSON snapshots
help               list commands
```

`mat` is an alias for `material`; `l`, `n` and `e` can be used instead of `list`, `add` and `edit` for catalogue commands. Toolbar actions remain available. The forms still perform validation and confirmation; a command is not permission to fabricate missing values.

## Fast part entry

Set the active project's unit first with `unit mm` or `unit m`. Values can be separated by **commas, spaces, underscores or hyphens** outside quotes:

```text
S,10,192,165,2
S 10 192 165 2
S_10_192_165_2
S-10-192-165-2
```

These mean sheet **thickness 10, length 192, width 165, quantity 2** in the project unit. If no material or grade is supplied, `Steel` and `ST37` are used. Specify both to override: `S 10 192 165 2 Steel S355`. No weight or price is assumed.

| Type | Dimension order, followed by quantity |
|---|---|
| S | thickness, length, width |
| P | outer diameter, wall thickness, length |
| R | diameter, length |
| L | leg A, leg B, thickness, length |
| SHS, RHS | width, height, wall thickness, length |
| TS, H, CH | height, flange width, web thickness, flange thickness, length |

Custom types use their registered dimension order, visible with `types`. Quote any type code, material or grade containing a separator: `S,10,192,165,2,"Carbon_Steel","S-355"` or `"CUST_A",10,1000,1`. Dot is the decimal separator. The backend assigns the ID. Existing and imported IDs are unchanged.

A directly signed negative such as `S,-10,192,165,2` is rejected. Hyphens between tokens are separators: `S-10-192-165-2` means positive values. Negative dimensions and quantities are invalid. Scientific notation with a negative exponent is rejected; use ordinary decimal notation. Empty comma-separated fields are rejected.

Procurement outputs are aggregate estimates, not cutting or nesting plans; verify before purchasing. Review missing-data exceptions, alternatives and the final result before relying on it.
