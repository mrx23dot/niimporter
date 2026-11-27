'''
  read ultiboard database
  read Kicad part
  insert Kicad part into database

  A new part touches these tables:
    tBlobs: a new lBlobID and the blob. The blob is 'CompressedElectronicsWorkbenchXML', then three size fields (uncompressed size, a zero, and the uncompressed size again), then the compressed length as a 4-byte little-endian integer, then the PKWARE DCL data.
    tObjects: a new lObjectID, folder lObjectTreeID=2 (smd) and object type lObjectTypeID=57 (UBLIB), with the name.
    SYS_PCB_PACKAGE: Package_ID, Pin_Number, Package_Type=name, Std_Pinout="1\r\n2…", PCB_Technology='SMT'.
    SYS_NEXT_ID: probably bumped for the package ID (Table 6).
'''

import os
import logging
from access_parser import AccessParser
import sys
import re
import subprocess
from xml.sax.saxutils import escape
from util import decompress, compress
import xml.etree.ElementTree as ET
from kiutils.footprint import Footprint
from conf import *

# Ultiboard's PCB component database file info:
# format: Microsoft Access Jet 3 / Jet 4 database
DB_PASSWORD = 'eMg87AVduF' # common
print('WARNING: its a recommended to checkpoint your database file', databaseFile)
newKicadPart = input('Input path to new .kicad_mod file:\n\t').replace('"','').strip()
assert newKicadPart.endswith('.kicad_mod')
NM = 1000000  # KiCad mm -> Ultiboard nm

def openDB(f):
  # silence harmless "Error while parsing MSysObjects table chunk." noise
  print('opening db',f)
  logging.getLogger('access_parser').setLevel(logging.CRITICAL)
  return AccessParser(f)

def getBlob(db, objectName):
  # tObjects.strObjectName -> tObjects.lBlobID -> tBlobs.blbBlob
  objs = db.parse_table('tObjects')
  idx = objs['strObjectName'].index(objectName)
  blobID = objs['lBlobID'][idx]
  blobs = db.parse_table('tBlobs')
  return blobs['blbBlob'][blobs['lBlobID'].index(blobID)]

def parseXml(s):
  root = ET.fromstring(s)  # <LibraryObject Schema=...>
  comp = root.find('.//UBComponent')
  print(root.tag, root.attrib, comp.get('Name') if comp is not None else None)

def partExists(db, name):
  return name in db.parse_table('tObjects')['strObjectName']

def _line(x1, y1, x2, y2):
  return ('<Polyline Class="CDrawPolyline" ObjectID="1108532572" Layer="66" LineColor="2" LineRGB="0" FillColor="2" FillRGB="0" ObjectInfo="38" LineThickness="203200" CurveMode="0" EndCap="0">'
    '<Object><Point Class="CDrawPoint" X="%d" Y="%d"/><Point Class="CDrawPoint" X="%d" Y="%d"/></Object></Polyline>\n' % (x1, y1, x2, y2))

def _attr(tag, value, x=0, y=0, ang=0):
  pts = ''.join('<Point Class="CDrawPoint" X="%d" Y="%d"/>' % (x, y) for _ in range(4))
  return ('<Attribute Class="CDrawAttribute" ObjectID="1108532566" Layer="66" LineColor="2" LineRGB="0" FillColor="2" FillRGB="0" ObjectInfo="16777252" LineThickness="155555" CurveMode="1" EndCap="0" Visibility="2" Tag="&amp;ASC%s" Value="&amp;ASC%s" TTFont="4294967295" Local="1" MaxViewingAngle="360000000" MinimumViewingAngle="0">'
    '<Object>%s</Object><TXTFormat Alignment="4" RefPointX="%d" RefPointY="%d" Angle="%d" Mirror="0" Italic="0" HorizontalSize="896000" VerticalSize="1400000"/></Attribute>\n'
    % (tag, escape(value), pts, x, y, ang))

def _attrs(body):
  return ('<ExtentableObject><AttributeInterface Class="CAttributeInterface"><Containers><AttributeContainer Class="CStoreAttributeContainer">'
    '<Store Class="CDrawingStore"><DataTreeContainer Class="CTreeDataContainer">\n%s</DataTreeContainer></Store></AttributeContainer></Containers></AttributeInterface></ExtentableObject>\n' % body)

def footprintToXml(fp):
  '''plain rectangular SMT pads + one silkscreen bbox rectangle; Y flipped (KiCad Y down)'''
  pins, xs, ys = [], [], []
  for p in fp.pads:
    w, h = p.size.X, p.size.Y
    if round(p.position.angle or 0) % 180 == 90:
      w, h = h, w
    x, y = round(p.position.X * NM), round(-p.position.Y * NM)
    hw, hh = round(w * NM / 2), round(h * NM / 2)
    xs += [x - hw, x + hw]; ys += [y - hh, y + hh]
    pins.append(
      '<SMT-Pin Class="CLayoutPinSMT" ObjectID="1108532567" Layer="511" LineColor="2" LineRGB="0" FillColor="2" FillRGB="0" ObjectInfo="36" LineThickness="0" CurveMode="0" EndCap="0" Mirrored="0" Rotation="0" UsePartSet="0" Fanouted="0" Solder-Paste-Mask="1" Solder-Resist-Mask="1">\n'
      + _attrs(_attr('NUMBER', str(p.number), x, y, 270000000))
      + '<Object><Point Class="CDrawPoint" X="%d" Y="%d"/></Object>\n' % (x, y)
      + '<Pad><LayoutPadRectangle Class="CLayoutPadRectangle" CenterX="%d" CenterY="%d" Rotation="0" ReliefType="3" CurrentNeckLength="1000" MaxNeckLength="1000" MinNeckLength="1000" MinTraceWidth="254000" ReliefSpokeWidth="2147483647" HalfWidth="%d" HalfHeight="%d"/></Pad>\n' % (x, y, hw, hh)
      + '<UBExtension ExtensionClass="CLayoutExtension" Clearance="254000" ClearToPad="254000" ClearToVia="254000" ClearToArea="254000" Erazor="0" Fixed="1" UseNetSet="0"/>\n</SMT-Pin>\n')
  m = 250000  # silkscreen margin around pads
  x1, y1, x2, y2 = min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m
  silk = _line(x1, y1, x2, y1) + _line(x2, y1, x2, y2) + _line(x2, y2, x1, y2) + _line(x1, y2, x1, y1)
  dx, dy, r = x1 - 1 * NM, y2, 150000  # pin1 dot: 1mm left of leftmost silk, at top; 0.3mm box
  silk += (_line(dx - r, dy - r, dx + r, dy - r) + _line(dx + r, dy - r, dx + r, dy + r)
    + _line(dx + r, dy + r, dx - r, dy + r) + _line(dx - r, dy + r, dx - r, dy - r))
  name = fp.entryName
  return ('<?xml version="1.0" encoding="ASCII"?>\n<LibraryObject Schema="62">\n'
    '<LibraryObject Class="CLibraryObject" ProgramVersion="12.0.0.0" RefPointX="0" RefPointY="0">\n<List Class="CDrwObList" DestroyContent="1">\n'
    '<UBComponent Class="CLayoutComponent" ObjectID="1113076903" Layer="511" LineColor="2" LineRGB="0" FillColor="2" FillRGB="0" ObjectInfo="16842756" LineThickness="0" CurveMode="1" EndCap="0" Rotation="0" MultiObjects="0" Mirrored="0" Name="&amp;ASC%s" Bottom="0" PinGateSwapping="18" TopComponentSpacing="2147483644" BottomComponentSpacing="2147483644" DefaultPadNeckLengthMax="0" DefaultPadNeckLengthMin="0" DefaultPadTraceWidth="1" SequenceInComponentGroup="0">\n'
    % escape(name)
    + _attrs(_attr('REFDES', 'x?') + _attr('VALUE', '?') + _attr('SHAPE', name))
    + '<Object>' + ''.join('<Point Class="CDrawPoint" X="%d" Y="%d"/>' % pt for pt in [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]) + '</Object>\n'
    + '<Group><Store Class="CDrawingStore"><DataTreeContainer Class="CTreeDataContainer">\n' + silk + ''.join(pins)
    + '</DataTreeContainer></Store><RefPoint Class="CRefPoint" X="0" Y="0"/></Group>\n'
    '<UBExtension ExtensionClass="CLayoutExtension" Clearance="254000" ClearToPad="254000" ClearToVia="254000" ClearToArea="254000" Erazor="0" Fixed="1" UseNetSet="15"/>\n'
    '</UBComponent>\n</List>\n</LibraryObject>\n<UsedFonts>\n<TTFont/>\n</UsedFonts>\n</LibraryObject>\n')

def insertFootprint(dbPath, db, fp):
  '''tBlobs + tObjects (smd folder, UBLIB type, like bpw34s) + SYS_PCB_PACKAGE + SYS_NEXT_ID'''
  # DB is Jet 3: 64-bit ACE driver refuses it -> 32-bit Jet 4.0 OLEDB via SysWOW64 PowerShell
  import tempfile
  blob = compress(footprintToXml(fp).encode('ascii'))
  blobID = max(db.parse_table('tBlobs')['lBlobID']) + 1
  objID = max(db.parse_table('tObjects')['lObjectID']) + 1
  nxt = db.parse_table('SYS_NEXT_ID')
  pkgID = max(nxt['Next_ID_Number'][nxt['Table_ID'].index(6)], max(db.parse_table('SYS_PCB_PACKAGE')['Package_ID']) + 1)
  pins = [str(p.number) for p in fp.pads]
  name = fp.entryName  # already filtered to [a-zA-Z0-9_]
  with tempfile.NamedTemporaryFile(delete=False, suffix='.bin') as f:
    f.write(blob)
  sql = [
    "INSERT INTO tObjects (lObjectID, lBlobID, lObjectTreeID, lUserID, lObjectTypeID, strObjectName) VALUES (%d,%d,2,0,57,'%s')" % (objID, blobID, name),
    "INSERT INTO SYS_PCB_PACKAGE (Package_ID, Pin_Number, Status, Manufacturer, Package_Type, Std_Pinout, PCB_Technology) VALUES (%d,%d,0,'Ultiboard','%s','%s','SMT')"
      % (pkgID, len(pins), name, '`r`n'.join(pins)),
    "UPDATE SYS_NEXT_ID SET Next_ID_Number=%d WHERE Table_ID=6" % (pkgID + 1),
  ]
  ps = r'''$ErrorActionPreference='Stop'
$c=New-Object System.Data.OleDb.OleDbConnection("Provider=Microsoft.Jet.OLEDB.4.0;Data Source=%s;Jet OLEDB:Database Password=%s")
$c.Open(); $t=$c.BeginTransaction()
$m=$c.CreateCommand(); $m.Transaction=$t
$m.CommandText="INSERT INTO tBlobs (lBlobID, lBlobSize, blbBlob) VALUES (%d,%d,?)"
$m.Parameters.Add("b",[System.Data.OleDb.OleDbType]::LongVarBinary).Value=[IO.File]::ReadAllBytes("%s")
[void]$m.ExecuteNonQuery(); $m.Parameters.Clear()
%s
$t.Commit(); $c.Close()''' % (dbPath, DB_PASSWORD, blobID, len(blob), f.name,
    '\n'.join('$m.CommandText="%s"; [void]$m.ExecuteNonQuery()' % s for s in sql))
  try:
    subprocess.run([r'C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe', '-NoProfile', '-Command', ps], check=True)
  finally:
    os.remove(f.name)
  print('inserted %s: obj %d blob %d pkg %d, %d pins' % (fp.entryName, objID, blobID, pkgID, len(pins)))

def preChecks():
  # needs exclusive DB acces
  try:
    listOfProcesses = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq ultiboard.exe'], capture_output=True, text=True).stdout.lower()
    for p in 'ultiboard.exe multisim.exe'.split():
      if p in listOfProcesses:
        sys.exit(f'error: {p} is running, close it first')
  except:
    input('failed to get processlist, make sure ultiboard/multisim not running, continue?')

preChecks()

# proc new part
fp = Footprint.from_file(newKicadPart)
fp.entryName = re.sub(r'[^a-zA-Z0-9_]', '', fp.entryName).strip()
for p in fp.pads:
  p.number = str(int(p.number))  # numeric pins only, raises ValueError on pad names
entryName=fp.entryName

db = openDB( os.path.abspath(databaseFile) )
if partExists(db, entryName):
  sys.exit('%s already in database' % entryName)

insertFootprint(os.path.abspath(databaseFile), db, fp)
