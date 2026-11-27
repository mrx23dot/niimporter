# What is it

Imports KiCad components into **National Instruments Multisim/Ultiboard**, only tested on v12

You still have to create the component, but saves you the time to make a pin perfect PCB footprint, and to type in the pin names, which are most of the work. You wouldn't go into production without reviewing footprint, would you.

# Limitations

* Only creates SMD pads, even when you provide THL part
* schematics symbol only contains pin names, not fancy (ambigous) layout

# Pre

* Find the KiCad component zip package for your part
  * e.g. https://www.snapeda.com/parts/

# Setup

* pip install -r requirements.txt
* create conf.py based on template
* add your database path from:
  ![path](img/getpath.jpg)
* create an smd group
  ![path](img/footprint.jpg)

# Import KiCad Footprint

* Close Multisim/Ultiboard
* python kicad2ultiboard.py
* Follow instructions
* Open Ultiboard, check new entry in database
* Rename/edit/move it as needed
* Double check pin numbering and at least package dimmensions
* time saved
  ![path](img/result.jpg)

# Import KiCad Pin names

* Leave Multisim/Ultiboard open
* python kicad2multisim.py
* provide .kicad_sym
  * take a note of number of pins
* Multisim, Tools/New component wizard
* Layout only
* Select the previously added footprint
* Give the correct number of pins, listed above, edit
  ![path](img/edit.jpg)
  File/save As to C:\tmp\sym_export.sym
  ![path](img/save.jpg)
* continue with the script, it swaps the numbers with appropiate names and overwrites the file
* read back the same (overwritten file
  ![path](img/read.jpg)
* time saved
  ![path](img/result2.jpg)
* auto assign pins to footprint pins

# Import ST cubeMX names

* For latest ST parts there is no KiCad lib yet
* but you can get the names from ST cubeMX configurator
* export pin out as .csv
* Leave Multisim/Ultiboard open
* python cubeMXcsv2multisim.py
* Provide .csv path
* Multisim, Tools/New component wizard
* Layout only
* Select the correct footprint
* Give the correct number of pins
  ![path](img/edit.jpg)
  File/save As to C:\tmp\sym_export.sym
  ![path](img/save.jpg)
* continue with the script, it swaps the numbers with appropiate names and overwrites the file
* read back the same (overwritten file
  ![path](img/read.jpg)
* time saved
  ![path](img/result3.jpg)
* fine tune names
* auto assign pins to footprint pins

# New Hope

* It gets a lot faster after you get use to it, do items in batch
* Ultiboard still beats any free CAD editor in usability
* Attach a file in a ticket if it fails
* written by AI..
