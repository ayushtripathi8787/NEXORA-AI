"""Source discovery, project records, and resumable datasheet comparisons."""
import io
import json
import re
from .books import normalize

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, name TEXT UNIQUE, notes TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS project_documents(project INTEGER, document INTEGER, PRIMARY KEY(project,document));
CREATE TABLE IF NOT EXISTS comparisons(id INTEGER PRIMARY KEY, project INTEGER, first INTEGER, second INTEGER,
    requirements TEXT, status TEXT DEFAULT 'paused', first_result TEXT, second_result TEXT);
"""

FINDINGS = {
    "Supply": r"power supply|supply voltage|operating voltage|\b\d+\s*v\s*(?:dc|ac)\b|\bvdc\b",
    "Output / protocol": r"4\s*(?:[-–~]|to)\s*20\s*m\s*a|rs[ -]?485|modbus|bacnet|dry contact|relay|output signal",
    "Detection range": r"detection range|measurement range|measuring range|\bppm\b|\bppb\b",
    "Controller dependency": r"controller|control panel|standalone|direct connection|gateway",
}
VENDOR = {
    "Supply": "What supply voltage and current does this exact model require?",
    "Output / protocol": "What signal or protocol is available at the sensor terminals? Please share the wiring diagram and register map where applicable.",
    "Detection range": "What quantity does this model detect, and what is its stated measurement or detection range?",
    "Controller dependency": "Can this exact sensor connect directly to our BMS input, or does it require a proprietary controller or gateway?",
}
IGNORE = set("the a an is are was to from and in for of my me on it can you please this that what where which find search show mention mentions pdf file document says does have has with how related about source page dekho dhundo batao ka ki ke hai mein किस में का के की कहाँ खोजो बताओ है".split())
ALIASES = (
    {"controller","gateway","panel","नियंत्रक"}, {"relay","contact","रिले"},
    {"power","supply","voltage","volt","वोल्ट"}, {"bms","integration","building"},
    {"output","interface","protocol"}, {"h2s","sulfide","sulphide"},
    {"water","liquid","puddle","wet","leak","पानी"}, {"works","operates","operating","operation"},
)


def tokens(text):
    return [word for word in normalize(text).split() if word not in IGNORE]


def find(store, query, project=None):
    query_tokens = tokens(query)
    phrase = " ".join(query_tokens)
    terms = set(query_tokens)
    if not terms:
        return []
    rows = store.rows("""SELECT p.id,p.document,p.location,p.body,d.name,
          EXISTS(SELECT 1 FROM originals WHERE document=d.id) AS pdf
          FROM passages p JOIN documents d ON d.id=p.document
          WHERE (? IS NULL OR EXISTS(SELECT 1 FROM project_documents pd WHERE pd.document=d.id AND pd.project=?))""",
                      (project,project))
    scores = []
    for row in rows:
        passage_tokens = tokens(row["body"])
        words = set(passage_tokens)
        row["phrase_match"] = len(query_tokens)>1 and (" "+phrase+" ") in (" "+" ".join(passage_tokens)+" ")
        exact = terms & words
        related = sum(bool(group & words) for group in ALIASES if group & (terms-exact))
        score = 3*len(exact)+related+4*row["phrase_match"]
        if len(terms)>=4 and len(exact)<2 and len(exact)+related<3:
            continue
        if score and (exact or related >= 2):
            scores.append((score,row))
    scores.sort(key=lambda pair:(-pair[0],-pair[1]["pdf"],pair[1]["id"]))
    results = []
    seen = set()
    for _,row in scores:
        key = row["document"],row["location"]
        if key in seen:
            continue
        seen.add(key)
        match = re.search(r"\b(?:"+"|".join(re.escape(term) for term in sorted(terms,key=lambda term:(-len(term),term)))+r")\b",row["body"],re.I)
        start = max(0,match.start()-90) if match else 0
        row["excerpt"] = row["body"][start:start+420].strip()
        results.append(row)
        if len(results)==6:
            break
    return results


def collect(db, document):
    rows = db.execute("SELECT location,body FROM passages WHERE document=? ORDER BY id",(document,))
    evidence = {field:[] for field in FINDINGS}
    for row in rows:
        for field, pattern in FINDINGS.items():
            samples = evidence[field]
            if len(samples)>=3:
                continue
            for match in re.finditer(pattern,row["body"],re.I):
                body = row["body"]
                start = max(0,match.start()-95)
                end = min(len(body),match.end()+135)
                if samples and samples[-1]["location"]==row["location"] and match.group() in samples[-1]["quote"]:
                    continue
                samples.append({"location":row["location"],"quote":body[start:end].strip()})
                if len(samples)>=3:
                    break
    return evidence


def step(store, job):
    """Checkpoint one source. A retry resumes from the remaining source."""
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM comparisons WHERE id=?",(job,)).fetchone()
        if not row:
            raise ValueError("Unknown comparison")
        if row["status"] != "complete":
            field, doc, status = ("first_result",row["first"],"paused") if row["first_result"] is None else ("second_result",row["second"],"complete")
            db.execute("UPDATE comparisons SET "+field+"=?,status=? WHERE id=?",
                       (json.dumps(collect(db,doc),ensure_ascii=False),status,job))
    return comparison(store,job)


def comparison(store, job):
    found = store.rows("""SELECT c.*,a.name AS first_name,b.name AS second_name FROM comparisons c
                       JOIN documents a ON a.id=c.first JOIN documents b ON b.id=c.second WHERE c.id=?""",(job,))
    if not found:
        raise ValueError("Unknown comparison")
    row = found[0]
    for field in ("first_result","second_result"):
        if row[field] is not None:
            row[field] = json.loads(row[field])
    row["questions"] = VENDOR
    return row


def overview(store):
    return {
        "projects":store.rows("SELECT * FROM projects ORDER BY name"),
        "links":store.rows("SELECT * FROM project_documents"),
        "jobs":store.rows("""SELECT c.id,c.project,c.status,a.name AS first_name,b.name AS second_name
                          FROM comparisons c JOIN documents a ON a.id=c.first JOIN documents b ON b.id=c.second
                          ORDER BY c.id DESC"""),
    }


def export(store, job, format):
    data = comparison(store,job)
    if data["status"]!="complete":
        raise ValueError("Finish both sources before exporting")
    columns = ["Parameter",data["first_name"],data["second_name"],"Vendor question"]
    def cell(result, field):
        return "\n\n".join(f'{entry["location"]}: {entry["quote"]}' for entry in result[field]) or "Not found in the indexed text. Confirm with the vendor."
    rows = [[field,cell(data["first_result"],field),cell(data["second_result"],field),VENDOR[field]] for field in FINDINGS]
    output = io.BytesIO()
    if format=="xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
        from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
        book=Workbook()
        sheet=book.active
        sheet.title="Sensor comparison"
        sheet.append([ILLEGAL_CHARACTERS_RE.sub("",value) for value in columns])
        for row in rows:
            sheet.append([ILLEGAL_CHARACTERS_RE.sub("",value) for value in row])
        sheet.freeze_panes="B2"
        for column,width in zip("ABCD",(25,56,56,56)):
            sheet.column_dimensions[column].width=width
        for row in sheet.iter_rows():
            for item in row:
                item.data_type="s"
                item.alignment=Alignment(wrap_text=True,vertical="top")
                if item.row==1:
                    item.font=Font(bold=True)
            sheet.row_dimensions[row[0].row].height=34 if row[0].row==1 else 170
        sheet.append(["Requirements",ILLEGAL_CHARACTERS_RE.sub("",data["requirements"])])
        sheet.cell(sheet.max_row,2).data_type="s"
        book.save(output)
    elif format=="docx":
        from docx import Document
        report=Document()
        report.add_heading("Sensor datasheet comparison",0)
        report.add_paragraph(data["requirements"])
        for field,first,second,question in rows:
            report.add_heading(field,1)
            report.add_paragraph(first,style=None).insert_paragraph_before(columns[1],style="Heading 2")
            report.add_paragraph(second).insert_paragraph_before(columns[2],style="Heading 2")
            report.add_paragraph(question)
        report.save(output)
    else:
        raise ValueError("Choose DOCX or XLSX")
    return output.getvalue()
