"""Tiny helper to write draw.io (diagrams.net) files with explicit, non-crossing routes.

Every node has a fixed position and every edge an explicit orthogonal route given as
absolute points: start point on the source border, optional bends, end point on the
target border. The draw.io files are the editable sources; PNG/SVG are exported with the
draw.io desktop CLI (see build_diagrams.py).
"""
from __future__ import annotations

from html import escape
from xml.sax.saxutils import quoteattr

FONT = "fontFamily=Helvetica;"

# Colour scheme shared by all StatueTwin diagrams (also shown in every legend).
KINDS = {
    "person": "shape=mxgraph.c4.person2;whiteSpace=wrap;html=1;align=center;fillColor=#08427B;strokeColor=#073B6F;fontColor=#ffffff;metaEdit=1;labelPosition=center;verticalLabelPosition=middle;verticalAlign=bottom;spacingBottom=6;",
    "ext_person": "shape=mxgraph.c4.person2;whiteSpace=wrap;html=1;align=center;fillColor=#6C6C6C;strokeColor=#4D4D4D;fontColor=#ffffff;labelPosition=center;verticalLabelPosition=middle;verticalAlign=bottom;spacingBottom=6;",
    "system": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#1168BD;strokeColor=#0B4884;fontColor=#ffffff;",
    "ext_system": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#8C8C8C;strokeColor=#6C6C6C;fontColor=#ffffff;",
    "container": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#2E75B6;strokeColor=#1F4E79;fontColor=#ffffff;",
    "worker": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#548235;strokeColor=#385723;fontColor=#ffffff;",
    "component": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#85BBF0;strokeColor=#5A9BD5;fontColor=#0B2545;",
    "gate": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#F4B183;strokeColor=#C55A11;fontColor=#3B1F00;",
    "infra": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#D9D9D9;strokeColor=#7F7F7F;fontColor=#1F1F1F;",
    "db": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;size=12;fillColor=#C55A11;strokeColor=#843C0C;fontColor=#ffffff;",
    "queue": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#7030A0;strokeColor=#4B2069;fontColor=#ffffff;",
    "exhibit": "rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor=#BF9000;strokeColor=#7F6000;fontColor=#ffffff;",
    "exhibit_db": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;size=12;fillColor=#BF9000;strokeColor=#7F6000;fontColor=#ffffff;",
    "step": "rounded=1;whiteSpace=wrap;html=1;arcSize=20;fillColor=#DEEBF7;strokeColor=#2E75B6;fontColor=#0B2545;",
    "step_ai": "rounded=1;whiteSpace=wrap;html=1;arcSize=20;fillColor=#E2F0D9;strokeColor=#548235;fontColor=#1E3B12;",
    "step_hyp": "rounded=1;whiteSpace=wrap;html=1;arcSize=20;fillColor=#FFF2CC;strokeColor=#BF9000;fontColor=#3F3000;",
    "decision": "rhombus;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#404040;fontColor=#1F1F1F;",
    "terminal": "ellipse;whiteSpace=wrap;html=1;fillColor=#404040;strokeColor=#262626;fontColor=#ffffff;",
    "stop_bad": "rounded=1;whiteSpace=wrap;html=1;arcSize=40;fillColor=#F8CBAD;strokeColor=#C00000;fontColor=#5A0000;",
    "note": "shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#FFF9E6;strokeColor=#BF9000;fontColor=#3F3000;align=left;spacingLeft=8;",
    "lifeline": "rounded=1;whiteSpace=wrap;html=1;arcSize=10;fillColor=#2E75B6;strokeColor=#1F4E79;fontColor=#ffffff;",
    "bar": "rounded=0;whiteSpace=wrap;html=1;fillColor=#262626;strokeColor=none;",
}
BOUNDARIES = {
    "system": "rounded=1;arcSize=2;html=1;whiteSpace=wrap;dashed=1;dashPattern=8 4;strokeColor=#1168BD;strokeWidth=2;fillColor=#F3F8FD;fontColor=#0B4884;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;fontStyle=1;fontSize=14;container=1;collapsible=0;",
    "workers": "rounded=1;arcSize=4;html=1;whiteSpace=wrap;dashed=1;dashPattern=6 4;strokeColor=#548235;strokeWidth=2;fillColor=#F1F8EC;fontColor=#385723;align=left;verticalAlign=top;spacingLeft=10;spacingTop=4;fontStyle=1;fontSize=13;container=1;collapsible=0;",
    "exhibit": "rounded=1;arcSize=3;html=1;whiteSpace=wrap;dashed=1;dashPattern=8 4;strokeColor=#BF9000;strokeWidth=2;fillColor=#FFFBEF;fontColor=#7F6000;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;fontStyle=1;fontSize=14;container=1;collapsible=0;",
    "network": "rounded=1;arcSize=3;html=1;whiteSpace=wrap;dashed=1;dashPattern=4 4;strokeColor=#7F7F7F;strokeWidth=2;fillColor=none;fontColor=#404040;align=left;verticalAlign=top;spacingLeft=10;spacingTop=4;fontStyle=1;fontSize=13;container=1;collapsible=0;",
    "host": "rounded=1;arcSize=2;html=1;whiteSpace=wrap;strokeColor=#404040;strokeWidth=2;fillColor=#FAFAFA;fontColor=#262626;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;fontStyle=1;fontSize=15;container=1;collapsible=0;",
    "lane": "rounded=0;html=1;whiteSpace=wrap;strokeColor=#BFBFBF;fillColor=#FBFBFB;fontColor=#404040;align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;fontStyle=1;fontSize=12;",
}
EDGES = {
    "sync": "strokeColor=#1F4E79;strokeWidth=2;endArrow=block;endFill=1;",
    "async": "strokeColor=#7030A0;strokeWidth=2;dashed=1;dashPattern=8 4;endArrow=open;endFill=0;",
    "data": "strokeColor=#C55A11;strokeWidth=2;endArrow=block;endFill=1;",
    "oneway": "strokeColor=#BF9000;strokeWidth=2;dashed=1;dashPattern=2 3;endArrow=block;endFill=1;",
    "event": "strokeColor=#548235;strokeWidth=2;dashed=1;dashPattern=8 4;endArrow=open;endFill=0;",
    "uses": "strokeColor=#7F7F7F;strokeWidth=1.5;dashed=1;dashPattern=4 4;endArrow=open;endFill=0;",
    "flow": "strokeColor=#404040;strokeWidth=2;endArrow=block;endFill=1;",
    "reply": "strokeColor=#595959;strokeWidth=1.5;dashed=1;dashPattern=6 4;endArrow=open;endFill=0;",
    "life": "strokeColor=#A6A6A6;strokeWidth=1.5;dashed=1;dashPattern=6 6;endArrow=none;",
}


def lbl(title: str, tech: str | None = None, desc: str | None = None) -> str:
    s = f"<b style='font-size:14px'>{escape(title)}</b>"
    if tech:
        s += f"<br><i style='font-size:11px'>[{escape(tech)}]</i>"
    if desc:
        s += f"<br><span style='font-size:11px'>{escape(desc)}</span>"
    return s


class Diagram:
    def __init__(self, name: str, title: str, width: int, height: int, subtitle: str | None = None):
        self.name, self.width, self.height = name, width, height
        self.cells: list[str] = []
        self.geo: dict[str, tuple[float, float, float, float]] = {}  # absolute
        self.n = 0
        self.text(title, 20, 10, width - 40, 34, size=20, bold=True, color="#1F2A44")
        if subtitle:
            self.text(subtitle, 20, 42, width - 40, 22, size=12, color="#595959", italic=True)

    def _id(self) -> str:
        self.n += 1
        return f"c{self.n}"

    def _cell(self, cid, value, style, x, y, w, h, parent="1", vertex=True):
        self.cells.append(
            f'<mxCell id="{cid}" value={quoteattr(value)} style={quoteattr(style)} '
            f'{"vertex" if vertex else "edge"}="1" parent="{parent}">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')

    def text(self, value, x, y, w, h, size=12, bold=False, color="#262626", italic=False, align="left"):
        st = (f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
              f"fontStyle={(1 if bold else 0) + (2 if italic else 0)};" + FONT)
        self._cell(self._id(), escape(value), st, x, y, w, h)

    def node(self, kind, label, x, y, w, h, size=12, extra="") -> str:
        cid = self._id()
        self._cell(cid, label, KINDS[kind] + f"fontSize={size};" + FONT + extra, x, y, w, h)
        self.geo[cid] = (x, y, w, h)
        return cid

    def boundary(self, kind, label, x, y, w, h) -> str:
        cid = self._id()
        self._cell(cid, escape(label), BOUNDARIES[kind] + FONT, x, y, w, h)
        self.geo[cid] = (x, y, w, h)
        # children are drawn with absolute coordinates on the root layer; the boundary is behind them
        return cid

    def edge(self, kind, src, dst, pts, label=None, label_pos=None, size=11, label_offset=(0, 0)) -> None:
        """pts: absolute points; pts[0] on the border of src, pts[-1] on the border of dst."""
        cid = self._id()
        (sx, sy, sw, sh), (tx, ty, tw, th) = self.geo[src], self.geo[dst]
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        style = (EDGES[kind] + "edgeStyle=none;rounded=1;html=1;"
                 f"exitX={(x0 - sx) / sw:.4f};exitY={(y0 - sy) / sh:.4f};exitDx=0;exitDy=0;exitPerimeter=0;"
                 f"entryX={(x1 - tx) / tw:.4f};entryY={(y1 - ty) / th:.4f};entryDx=0;entryDy=0;entryPerimeter=0;"
                 f"fontSize={size};fontColor=#1F1F1F;labelBackgroundColor=#FFFFFF;" + FONT)
        way = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts[1:-1])
        lab = escape(label).replace("\n", "<br>") if label else ""
        rel = "" if label_pos is None else f' x="{label_pos}"'
        off = f'<mxPoint x="{label_offset[0]}" y="{label_offset[1]}" as="offset"/>'
        self.cells.append(
            f'<mxCell id="{cid}" value={quoteattr(lab)} style={quoteattr(style)} edge="1" parent="1" '
            f'source="{src}" target="{dst}"><mxGeometry{rel} relative="1" as="geometry">'
            f'<Array as="points">{way}</Array>{off}</mxGeometry></mxCell>')

    def line(self, kind, pts, label=None, size=11, label_pos=None, label_offset=(0, 0)) -> None:
        """Free edge between absolute points (used for sequence messages)."""
        cid = self._id()
        style = EDGES[kind] + "edgeStyle=none;html=1;" + f"fontSize={size};fontColor=#1F1F1F;labelBackgroundColor=#FFFFFF;" + FONT
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        way = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts[1:-1])
        rel = "" if label_pos is None else f' x="{label_pos}"'
        self.cells.append(
            f'<mxCell id="{cid}" value={quoteattr(escape(label).replace(chr(10), "<br>") if label else "")} style={quoteattr(style)} edge="1" parent="1">'
            f'<mxGeometry{rel} relative="1" as="geometry"><mxPoint x="{x0}" y="{y0}" as="sourcePoint"/>'
            f'<mxPoint x="{x1}" y="{y1}" as="targetPoint"/><Array as="points">{way}</Array>'
            f'<mxPoint x="{label_offset[0]}" y="{label_offset[1]}" as="offset"/></mxGeometry></mxCell>')

    def legend(self, x, y, items, w=330, title="Legend") -> None:
        """items: list of ("node", kind, text) or ("edge", kind, text) or ("boundary", kind, text)."""
        row = 30
        h = 40 + row * len(items)
        self._cell(self._id(), "", "rounded=1;arcSize=4;html=1;fillColor=#FFFFFF;strokeColor=#7F7F7F;strokeWidth=1.5;", x, y, w, h)
        self.text(title, x + 12, y + 6, w - 24, 24, size=13, bold=True, color="#1F2A44")
        for i, (what, kind, txt) in enumerate(items):
            yy = y + 36 + i * row
            if what == "node":
                st = KINDS[kind]
                if "person2" in st:
                    self._cell(self._id(), "", st, x + 22, yy - 2, 22, 26)
                else:
                    self._cell(self._id(), "", st, x + 12, yy + 2, 44, 20)
            elif what == "boundary":
                st = BOUNDARIES[kind].replace("container=1;", "")
                self._cell(self._id(), "", st, x + 12, yy + 2, 44, 20)
            else:
                self.line(kind, [(x + 10, yy + 12), (x + 58, yy + 12)])
            self.text(txt, x + 68, yy, w - 76, 24, size=11)

    def xml(self) -> str:
        body = "".join(self.cells)
        return (f'<mxfile host="drawio" type="device"><diagram id="{self.name}" name="{escape(self.name)}">'
                f'<mxGraphModel dx="{self.width}" dy="{self.height}" grid="1" gridSize="10" guides="1" tooltips="1" '
                f'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.width}" pageHeight="{self.height}" '
                f'background="#FFFFFF" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}'
                f'</root></mxGraphModel></diagram></mxfile>')
