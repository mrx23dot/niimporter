# pip install cchardet lxml beautifulsoup4  -U

from bs4 import BeautifulSoup
import re
import util

pnatRe = re.compile(r'(<PNaT\b[^>]*?\bTxt=")([^"]*)(")')

def extractPins(txt):
  inList = dict()
  cntPerPin=dict()
  for line in util.readFile(fileIn, utf=True):
    line=line.replace('"','')
    line=line.split(',')
    pin,name = line[0], line[1]

    #drop other lines
    try:
      int(pin)
    except:
      continue

    name=name.split()[0]
    for c in '()/':
      name=name.split(c)[0]
    name=name.strip()[:6]

    cnt=cntPerPin.get(name, 0)
    cnt+=1
    cntPerPin[name]=cnt

    if cnt > 1:
      name=f'{name}{cnt}'

    inList[pin]=name
  return inList

def parseXML(txt):
  root = BeautifulSoup('\n'.join(txt), 'xml')  # 'xml' for xml
  return root

def swapPinNames(text, ref):
  missing = []
  def repl(m):
    old = m.group(2)
    new = ref.get(old)
    if new is None:
      missing.append(old)
      return m.group(0)
    return f'{m.group(1)}{new}{m.group(3)}'
  out, n = pnatRe.subn(repl, text)
  print(f'PNaT nodes: {n}, replaced: {n - len(missing)}, not found: {missing}')
  return out

if __name__ == '__main__':
  fileIn = input('Give path for .csv from cubeMX\n\t')
  assert fileIn.endswith('.csv')

  templateFile = 'C:\\tmp\\sym_export.sym'
  input(f'\nExport .sym from Multisim/PartWizard, with correct pin count, save it to:\n\t{templateFile}\ndone?')
  reference=extractPins(util.readFile(fileIn, utf=True))
  template=parseXML(util.readFile(templateFile, utf=True))

  symText = util.readFile(templateFile, utf=True)
  symText = swapPinNames('\n'.join(symText), reference)
  util.writeFile(templateFile, [symText])
  print('written:', templateFile)
