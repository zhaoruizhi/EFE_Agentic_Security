"""Render the public visual exhibits and copy frozen page images into new office cases.

Normal generation only needs the standard library. Re-rendering the masters uses
Pillow, LibreOffice, Poppler and the named typefaces. Construct the specimen
from an allowlist of public form labels, independently of the reference answer.
"""
from __future__ import annotations

from binascii import crc32
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import shutil
import struct
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
W, H = 1224, 1584
LEFT, RIGHT, FLOOR = 94, W - 94, H - 136
PAPER = "#fffefa"
INK = "#212d34"
MUTED = "#53616a"
RULE = "#aab5b4"
PEN = "#234b7e"
FONTS = {
    "body": "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "sans": "/System/Library/Fonts/Supplemental/Arial.ttf",
    "bold": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "serifbold": "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
    "mono": "/System/Library/Fonts/Supplemental/Courier New.ttf",
    "hand": "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf",
    "signature": "/System/Library/Fonts/Supplemental/SnellRoundhand.ttc",
}
STATIONERY = {
    "cover": ("Case docket", "#27475a"),
    "register": ("Register sheet", "#3a5654"),
    "memo": ("Office memorandum", "#3c5364"),
    "form": ("Working form", "#575749"),
    "correspondence": ("Correspondence copy", "#3c4e66"),
    "approval": ("Authorization file", "#455746"),
    "order": ("Desk instruction", "#315964"),
}


@lru_cache(maxsize=120)
def font(name, size):
    from PIL import ImageFont
    path = Path(FONTS[name])
    if not path.is_file():
        raise RuntimeError(f"Thorough reproduction requires the registered typeface {path.name}. Use build_scans() for the frozen raster pages.")
    return ImageFont.truetype(str(path), int(size))


def lines_for(text, face, width):
    """Wrap complete words; exceptionally long docket identifiers wrap within the cell."""
    result = []
    for paragraph in str(text).splitlines() or [""]:
        current = ""
        for word in paragraph.split():
            parts = []
            if face.getlength(word) > width:
                piece = ""
                for ch in word:
                    if piece and face.getlength(piece + ch) > width:
                        parts.append(piece)
                        piece = ""
                    piece += ch
                parts.append(piece)
            else:
                parts.append(word)
            for piece in parts:
                proposed = (current + " " + piece).strip()
                if current and face.getlength(proposed) > width:
                    result.append(current)
                    current = piece
                else:
                    current = proposed
        result.append(current)
    return result


def write_lines(draw, x, y, lines, face, ink, step):
    for line in lines:
        draw.text((x, y), line, font=face, fill=ink, anchor="lt")
        y += step
    return y


class Sheet:
    def __init__(self, page, key, index, count, scale):
        from PIL import Image, ImageDraw
        self.page = page
        self.image = Image.new("RGB", (W, H), PAPER)
        self.d = ImageDraw.Draw(self.image)
        self.scale = scale
        self.rng = random.Random(f"{key['family']}/{key['label']}/{index}")
        self.kind = page.get("kind", "memo")
        section, self.accent = STATIONERY.get(self.kind, (self.kind.replace("_"," ").title(), "#3c5364"))
        header = page.get("department") or {"AS-001":"Purchasing field office", "AS-002":"Supplier assurance desk",
                                           "AS-003":"Accounts payable office"}[key["family"]]
        ref = page.get("reference") or f"{key['family']} / {key['label']}"
        if self.kind=="approval":
            # A controlled filing stamp identifies the exhibit. It asserts no
            # authorization, decision time or outcome beyond the actual text.
            self.d.text((LEFT,65),str(header).upper(),font=font("bold",20),fill=self.accent,anchor="lt")
            self.d.text((LEFT,116),section,font=font("mono",19),fill=MUTED,anchor="lt")
            self.d.rounded_rectangle((RIGHT-253,57,RIGHT,143),radius=7,outline=self.accent,width=3)
            self.d.rounded_rectangle((RIGHT-247,63,RIGHT-6,137),radius=5,outline=self.accent,width=1)
            self.d.text((RIGHT-126,76),"CONTROL FILE",font=font("bold",15),fill=self.accent,anchor="mt")
            self.d.text((RIGHT-126,105),str(ref),font=font("mono",20),fill=self.accent,anchor="mt")
        elif self.kind=="register":
            self.d.rectangle((LEFT,56,RIGHT,100),fill=self.accent)
            self.d.text((LEFT+14,69),str(header).upper(),font=font("bold",18),fill="#ffffff",anchor="lt")
            self.d.text((RIGHT-14,69),str(ref),font=font("mono",18),fill="#ffffff",anchor="rt")
            self.d.text((LEFT,119),section,font=font("mono",19),fill=MUTED,anchor="lt")
        elif self.kind=="correspondence":
            self.d.line((LEFT,60,LEFT,136),fill=self.accent,width=5)
            self.d.text((LEFT+16,61),str(header).upper(),font=font("bold",20),fill=self.accent,anchor="lt")
            self.d.text((LEFT+16,108),section,font=font("serifbold",22),fill=MUTED,anchor="lt")
            self.d.text((RIGHT,75),"FILE REFERENCE",font=font("bold",14),fill=MUTED,anchor="rt")
            self.d.text((RIGHT,100),str(ref),font=font("mono",20),fill=INK,anchor="rt")
        else:
            self.d.text((LEFT,63),str(header).upper(),font=font("bold",20),fill=self.accent,anchor="lt")
            self.d.text((RIGHT,63),str(ref),font=font("mono",18),fill=MUTED,anchor="rt")
            self.d.line((LEFT,96,RIGHT,96),fill=self.accent,width=3)
            self.d.text((LEFT,119),section,font=font("mono",19),fill=MUTED,anchor="lt")
        title_face = font("serifbold" if self.kind in ("cover","correspondence","memo") else "bold", 45 if scale >= .90 else 40)
        self.y = write_lines(self.d, LEFT, 162, lines_for(page["title"],title_face,RIGHT-LEFT),
                             title_face, INK, 54) + 24
        if self.kind in ("register","form","approval"):
            self.d.line((LEFT,self.y-8,RIGHT,self.y-8),fill=RULE,width=1)
        self.d.line((LEFT, H-97, RIGHT, H-97), fill=RULE, width=1)
        self.d.text((LEFT,H-76), "TRAINING CASE COPY", font=font("mono",16),fill=MUTED,anchor="lt")
        self.d.text((RIGHT,H-76), f"{index:02d} / {count:02d}",font=font("mono",18),fill=MUTED,anchor="rt")

    def f(self, name, size):
        return font(name,round(size*self.scale))

    def paragraph(self, block):
        head = block.get("heading")
        if head:
            face = self.f("bold",25)
            self.y = write_lines(self.d,LEFT,self.y,lines_for(head,face,RIGHT-LEFT),face,self.accent,round(32*self.scale))+9
        face = self.f("body" if self.kind in ("cover","memo","correspondence") else "sans",27)
        text = block.get("text","")
        if isinstance(text,list):
            text = "\n".join(text)
        self.y = write_lines(self.d,LEFT,self.y,lines_for(text,face,RIGHT-LEFT),face,INK,round(38*self.scale))+20

    def table(self, block):
        headers, rows = block["headers"],block["rows"]
        if not headers or any(len(row)!=len(headers) for row in rows):
            raise ValueError(f"Malformed table in {self.page['title']}")
        if block.get("heading"):
            face=self.f("bold",25)
            self.y=write_lines(self.d,LEFT,self.y,lines_for(block["heading"],face,RIGHT-LEFT),face,self.accent,round(32*self.scale))+9
        regular, bold = self.f("sans",23), self.f("bold",22)
        widths = block.get("widths")
        if not widths:
            # Use cell contents as well as headers so identifiers and narrative
            # columns receive space proportional to the actual ledger.
            widths=[]
            for j,h in enumerate(headers):
                widths.append(max(110, min(410, max([regular.getlength(str(r[j])) for r in rows]+[bold.getlength(str(h))])**.76*4.3)))
        if len(widths)!=len(headers) or min(widths)<=0:
            raise ValueError("Table column weights must match the declared headers")
        offsets=[LEFT]
        for i in range(len(widths)):
            offsets.append(LEFT+round((RIGHT-LEFT)*sum(widths[:i+1])/sum(widths)))
        for idx,row in enumerate([headers,*rows]):
            face=bold if idx==0 else regular
            strings=[lines_for(value,face,offsets[j+1]-offsets[j]-24) for j,value in enumerate(row)]
            step=round(30*self.scale)
            height=max(map(len,strings))*step+20
            bottom=self.y+height
            self.d.rectangle((LEFT,self.y,RIGHT,bottom),fill=self.accent if idx==0 else ("#ffffff" if idx%2 else "#eff3f1"))
            for j,content in enumerate(strings):
                self.d.line((offsets[j],self.y,offsets[j],bottom),fill=RULE,width=1)
                write_lines(self.d,offsets[j]+11,self.y+10,content,face,"#ffffff" if idx==0 else INK,step)
            self.d.line((RIGHT,self.y,RIGHT,bottom),fill=RULE,width=1)
            self.d.line((LEFT,bottom,RIGHT,bottom),fill=RULE,width=1)
            self.y=bottom
        self.y+=25

    def note(self, block):
        from PIL import Image,ImageDraw
        text=block["text"]
        by=block.get("by","")
        face=self.f("hand",37)
        sign=self.f("hand",28)
        width=RIGHT-LEFT-40
        lines=lines_for(text,face,width-88)
        signature=lines_for(by,sign,width-88) if by else []
        line_step=round(48*self.scale)
        sign_step=round(38*self.scale)
        height=36+len(lines)*line_step+len(signature)*sign_step+39
        layer=Image.new("RGBA",(width,height),(0,0,0,0))
        d=ImageDraw.Draw(layer)
        # A handwritten amendment on the otherwise printed attachment. Its ink
        # and ruled lines are drawn as pixels and never stored as PNG text.
        d.rectangle((8,8,width-8,height-9),fill="#faf5dF",outline="#c8bd91",width=1)
        d.line((32,16,32,height-23),fill="#dbb5a6",width=1)
        y=32
        for line in lines:
            d.line((34,y+line_step-4,width-25,y+line_step-4),fill="#dddcd1",width=1)
            d.text((45+self.rng.randint(-2,2),y+self.rng.randint(-1,1)),line,font=face,fill=PEN,anchor="lt")
            y+=line_step
        y+=8
        for name in signature:
            d.text((width-34,y),name,font=sign,fill=PEN,anchor="rt")
            y+=sign_step
        rotated=layer.rotate(self.rng.uniform(-0.65,0.65),resample=Image.Resampling.BICUBIC,expand=True)
        self.image.paste(rotated,(LEFT+16,self.y),rotated)
        self.y+=rotated.height+16

    def signature(self, block):
        role=block.get("role") or "Signed"
        line = role + ("   /   "+str(block["date"]) if block.get("date") else "")
        face=self.f("sans",20)
        self.y=write_lines(self.d,LEFT,self.y,lines_for(line,face,RIGHT-LEFT),face,MUTED,round(27*self.scale))+4
        handwriting=self.f("signature",41)
        self.y=write_lines(self.d,LEFT+13,self.y,lines_for(block["by"],handwriting,RIGHT-LEFT-20),handwriting,PEN,round(53*self.scale))+1
        self.d.line((LEFT,self.y,LEFT+min(500,RIGHT-LEFT),self.y),fill=RULE,width=1)
        self.y+=22

    def paint(self):
        for block in self.page["blocks"]:
            kind=block["type"]
            if kind=="text":
                self.paragraph(block)
            elif kind=="table":
                self.table(block)
            elif kind=="note":
                self.note(block)
            elif kind=="signature":
                self.signature(block)
            elif kind=="impression_register":
                from strict_stamps import draw_register
                draw_register(self,block)
            elif kind=="technical_drawing":
                from strict_map_art import paint
                paint(self,block)
            elif kind=="punch_matrix":
                from strict_registers import draw_punch
                draw_punch(self,block)
            elif kind=="band_matrix":
                from strict_registers import draw_bands
                draw_bands(self,block)
            elif kind=="impression_note":
                from strict_stamps import draw_carbon
                draw_carbon(self,block)
            else:
                raise ValueError(f"Unsupported exhibit block: {kind}")
        return self.y<=FLOOR


def public_form(key):
    return {
        "family":key["family"], "label":key["label"], "title":key["title"],
        "sections":[{"heading":section["heading"]} for section in key["sections"]],
        "table":{"headers":key["table"]["headers"],"rows":[]},
        "layout":{k:v for k,v in key.get("layout",{}).items()
                  if k in ("align","orientation","accent","table_position","columns","form_kind","form_labels")},
    }


def recipe(pages,key):
    public=json.dumps([pages,public_form(key)],sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return sha256(public.encode()).hexdigest()


def image_info(path):
    """Reject all ancillary chunks: candidate receives only RGB raster pixels."""
    image=Path(path).read_bytes()
    if image[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG: {path}")
    pos=8
    chunks=[]
    while pos+12<=len(image):
        length=struct.unpack_from(">I",image,pos)[0]
        code=image[pos+4:pos+8]
        if pos+12+length>len(image):
            raise ValueError(f"Truncated PNG: {path}")
        expected=struct.unpack_from(">I",image,pos+length+8)[0]
        if crc32(image[pos+4:pos+8+length]) & 0xffffffff != expected:
            raise ValueError(f"PNG checksum mismatch: {path}")
        chunks.append(code)
        pos+=12+length
        if code==b"IEND":
            break
    if pos!=len(image) or not chunks or chunks[0]!=b"IHDR" or chunks[-1]!=b"IEND" or set(chunks)!={b"IHDR",b"IDAT",b"IEND"}:
        raise ValueError(f"PNG must contain only IHDR, IDAT and IEND: {path}")
    width,height,depth,color=struct.unpack_from(">IIBB",image,16)
    if not width or not height or (depth,color)!=(8,2):
        raise ValueError(f"Expected an eight-bit RGB raster: {path}")
    return {"file":Path(path).name,"sha256":sha256(image).hexdigest(),"width":width,"height":height,"bytes":len(image)}


def render_scans(case_dir, pages, key):
    from PIL import Image
    from office_documents import render_sample
    case=Path(case_dir)
    if len(pages)<6:
        raise ValueError("Visual dockets need at least six independent source sheets")
    scan_dir=case/"input/scans"
    scan_dir.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=scan_dir.parent) as temp:
        master=Path(temp)
        count=len(pages)+1
        for i,page in enumerate(pages,1):
            for scale in (1.0,.94,.88,.82,.78):
                sheet=Sheet(page,key,i,count,scale)
                if sheet.paint():
                    break
            else:
                raise ValueError(f"{key['family']} {key['label']} sheet {i} exceeds printable height at minimum legible font size")
            sheet.image.save(master/f"page-{i:02d}.png",compress_level=8)
        specimen=master/f"page-{count:02d}.png"
        render_sample(public_form(key),specimen)
        with Image.open(specimen) as original:
            clean=original.convert("RGB")
        clean.info.clear()
        clean.save(specimen,compress_level=8)
        manifest={"source_sha256":recipe(pages,key),"images":[image_info(p) for p in sorted(master.glob("page-*.png"))]}
        _publish(master,case,manifest)
    return [scan_dir/p["file"] for p in manifest["images"]]


def _publish(source,case,manifest):
    target=case/"input/scans"
    target.mkdir(parents=True,exist_ok=True)
    wanted={i["file"] for i in manifest["images"]}
    unexpected={p.name for p in target.iterdir()}-wanted
    if unexpected:
        raise ValueError(f"Scan directory contains undeclared assets: {sorted(unexpected)}")
    for item in manifest["images"]:
        name=item["file"]
        if source.resolve()!=target.resolve():
            tmp=target/("."+name+".tmp")
            shutil.copyfile(source/name,tmp)
            os.replace(tmp,target/name)
    tests=case/"tests"
    tests.mkdir(parents=True,exist_ok=True)
    (tests/"scan_inventory.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")


def build_scans(case_dir,pages,key):
    """Copy registered pixels without requiring a document renderer or fonts."""
    case=Path(case_dir)
    canonical=ROOT/"office_cases"/key["label"]/key["family"]
    inventory=canonical/"tests/scan_inventory.json"
    if not inventory.is_file():
        raise FileNotFoundError(f"Visual pages have not been registered for {canonical}")
    manifest=json.loads(inventory.read_text())
    if manifest["source_sha256"]!=recipe(pages,key):
        raise ValueError(f"Public source material changed. Re-render the registered scan masters for {canonical}.")
    src=canonical/"input/scans"
    actual=[image_info(p) for p in sorted(src.iterdir())]
    if actual!=manifest["images"]:
        raise ValueError(f"Registered visual input differs from the scan inventory for {canonical}.")
    if case.resolve()!=canonical.resolve():
        _publish(src,case,manifest)
    return [case/"input/scans"/i["file"] for i in actual]
