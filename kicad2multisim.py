import re
from kiutils.symbol import SymbolLib
import cubeMXcsv2multisim
import util
import conf

def extractPins(o):
  pins=[]
  seenPinNumbers=set()
  for sym in o.symbols:
    for unit in sym.units:  # pins live in sub-units (name_U_S)
      for p in unit.pins:
        pn=int(p.number)
        assert pn not in seenPinNumbers
        seenPinNumbers.add(pn)
        pins.append((pn, p.name))
  pins.sort(key=lambda tup: tup[0], reverse=False)
  return pins

def sanityCheck(nums):
  gaps = sorted(set(range(1, max(nums) + 1)) - set(nums))
  if len(gaps)>0:
    print('gaps:', ','.join(map(str, gaps)))

def formatName(pinsFrm):
  # ~{RESET}  => NRESET
  return [(n, re.sub(r'~\{([^}]*)\}', r'N\1', name)) for n, name in pinsFrm]
assert formatName([(1, '~{RESET}'), (2, 'SPI_~{CS}'), (3, 'VBAT')]) == [(1, 'NRESET'), (2, 'SPI_NCS'), (3, 'VBAT')]

def swapNames(pinsNms):
  '''rename per commonSwaps (exact match)'''
  return [(n, conf.PIN_NAME_SWAPS.get(name, name)) for n, name in pinsNms]
assert swapNames([(1, 'RESERVED'), (2, 'RESERVED'), (3, 'VBAT')]) == [(1, 'NC'), (2, 'NC'), (3, 'VBAT')]

def checkNames(pinsChk):
  '''list pins whose name has chars outside a-zA-Z0-9_'''
  bad = [p for p in pinsChk if re.search(r'[^a-zA-Z0-9_]', p[1])]
  if len(bad)>0:
    print('bad names:', *bad, sep='\n  ')
  return bad

def dedup(pinsD):
  # GND, GND2
  cntPerPin=dict()
  pinsD2=[]
  for num,name in pinsD:
    cnt=cntPerPin.get(name, 0)
    cnt+=1
    cntPerPin[name]=cnt

    if cnt > 1:
      name=f'{name}{cnt}'
    pinsD2.append((num,name))
  return pinsD2

# instruction
symbolIn = input('Input path to new .kicad_sym file:\n\t').replace('"','').strip()
assert symbolIn.endswith('.kicad_sym')
ctx = SymbolLib.from_file(symbolIn)
pins = extractPins(ctx)
sanityCheck([p[0] for p in pins])
pins = formatName(pins)
pins = swapNames(pins)
checkNames(pins)
pins = dedup(pins)
print(f'  got {len(pins)} pins')

# template
templateIn = 'C:\\tmp\\sym_export.sym'
input(f'\nExport .sym from Multisim/PartWizard, with correct pin count, save it to:\n\t{templateIn}\ndone?')
templateTxt = util.readFile(templateIn)
numofPinsInTempl = ''.join(templateTxt).count('PNaTLS')
print(f'  found {numofPinsInTempl} pins')
assert numofPinsInTempl == len(pins)

# lookup
commonFormat=dict()
for nu,na in pins:
  commonFormat[str(nu)]=na
templateTxt = cubeMXcsv2multisim.swapPinNames('\n'.join(templateTxt), commonFormat)
util.writeFile(templateIn, [templateTxt])
print('done, now Open same file in Multisim/SymbolEditor')
