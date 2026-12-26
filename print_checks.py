import fitz,os
from pathlib import Path
out=Path(os.environ['OUT'])
for file in out.glob('*.pdf'):
 doc=fitz.open(file)
 text=[]
 for i,page in enumerate(doc):
  text.append(page.get_text())
  page.get_pixmap().save(str(file.with_suffix(''))+'-'+str(i)+'.png')
 file.with_suffix('.paper.txt').write_text('\n'.join(text),encoding='utf8')
