"use strict";
const $ = id => document.getElementById(id);
const node = (tag, content) => {
  const item = document.createElement(tag);
  if (content !== undefined) item.textContent = content;
  return item;
};
const fmt = value => value == null ? "—" : value.toLocaleString("en-GB", {maximumFractionDigits: 2});
async function post(url, body) {
  let res;
  for (let attempt=0; attempt<2; attempt++) {
    res=await fetch(url, {method:"POST", headers:{"X-Folio":"1"}, body});
    if (url!=="/api/analyse" || ![502,503,504].includes(res.status) || attempt) break;
    await new Promise(resolve=>setTimeout(resolve,700));
  }
  if (!res.headers.get("Content-Type")?.includes("application/json")) {
    throw new Error("The cloud service did not respond. Please retry.");
  }
  const result = await res.json();
  if (!res.ok) throw new Error(result.error || "Please retry.");
  return result;
}
if ($("publish")) $("publish").onclick = async () => {
  $("publish").disabled = true;
  $("status").textContent = "Updating the warehouse…";
  try {
    await post("/api/publish");
    location.reload();
  } catch (err) {
    $("status").textContent = err.message;
    $("publish").disabled = false;
  }
};
function ranked(title, entries) {
  const section = node("section");
  section.append(node("h3", title));
  if (!entries.length) section.append(node("p","No matching words."));
  for (const [term, count] of entries) {
    const row = node("div");
    row.className = "rank";
    const bar = node("meter");
    bar.max = entries[0][1]; bar.value = count; bar.setAttribute("aria-label",term);
    row.append(node("span",term),bar,node("b",fmt(count)));
    section.append(row);
  }
  return section;
}
function display(items, opts) {
  const table = node("table"), head = table.createTHead().insertRow();
  const body = table.createTBody();
  const cols = ["File","Source","Server ms","Words","Sentences"];
  if (opts.includes("lengths")) cols.push("Mean","Median","SD");
  if (opts.includes("words")) cols.push("Top word");
  if (opts.includes("starts")) cols.push("Top starter");
  cols.forEach(col => head.append(node("th",col)));
  $("details").replaceChildren();
  for (const r of items) {
    const row = body.insertRow();
    row.insertCell().textContent = r.filename;
    if (r.error) {
      const problem = row.insertCell(); problem.colSpan = cols.length-1;
      problem.textContent = r.error; problem.className="error"; continue;
    }
    const source = row.insertCell(); source.textContent = r.cached ? "Cached" : "Fresh";
    source.className = r.cached ? "hit" : "fresh";
    [r.ms,r.tokens,r.sentences].forEach(n => row.insertCell().textContent = fmt(n));
    if (r.lengths) [r.lengths.mean,r.lengths.median,r.lengths.sd].forEach(n => row.insertCell().textContent=fmt(n));
    for (const key of ["words","starts"]) if (r[key]) row.insertCell().textContent = r[key][0]?.[0] || "—";
    const more = node("details"), pair = node("div");
    pair.className="pair";
    more.append(node("summary",r.filename + "  /  " + (r.cached?"Cached":"Fresh")),
      node("p","First stored as " + r.original + " on " + r.created.slice(0,19).replace("T"," ") + " UTC"),
      node("code","SHA-256  " + r.sha256));
    if (r.words) pair.append(ranked("Word frequency",r.words));
    if (r.starts) pair.append(ranked("Sentence starters",r.starts));
    more.append(pair); $("details").append(more);
  }
  $("compare").replaceChildren(table);
  $("results").hidden=false;
}
if ($("analyse")) {
  let files=[], busy=false;
  function select(list) {
    if (busy) return;
    if (list.length>14) { $("status").textContent="Choose at most 14 files."; return; }
    files=Array.from(list);
    $("results").hidden=true;
    $("queue").replaceChildren();
    files.forEach((f,i) => {
      const tag=node("button",f.name+"  ×"); tag.type="button";
      tag.setAttribute("aria-label","Remove "+f.name);
      tag.onclick=()=>select(files.filter((_,j)=>j!==i));
      $("queue").append(tag);
    });
    $("status").textContent=files.length ? files.length+" selected" : "Choose files to begin.";
  }
  $("choose").onclick=()=>$("files").click();
  $("files").onchange=e=>{select(e.target.files);e.target.value="";};
  $("sample").onclick=()=>select([
    new File(["The tide rose. The harbour lamps flickered. At dawn the tide fell."],"Harbour.txt"),
    new File(["Wind brushed the pines! A pine swayed. Wind shook loose a dozen cones."],"Woodland.txt")
  ]);
  const zone=$("drop");
  zone.ondragover=e=>{e.preventDefault();zone.classList.add("over");};
  zone.ondragleave=()=>zone.classList.remove("over");
  zone.ondrop=e=>{e.preventDefault(); zone.classList.remove("over"); select(e.dataTransfer.files);};
  $("analyse").onsubmit=async e=>{
    e.preventDefault();
    const opts=new FormData(e.target).getAll("analysis");
    if (busy) return;
    if (!files.length || !opts.length) {
      $("status").textContent="Choose at least one file and one analysis.";return;
    }
    busy=true;
    const controls=e.target.querySelectorAll("input,button");
    controls.forEach(x=>x.disabled=true);
    $("results").hidden=true;
    $("status").textContent="Analysing…";
    const items=[], start=performance.now();
    let next=0, done=0;
    async function work() {
      while (next<files.length) {
        const i=next++, f=files[i], body=new FormData();
        body.append("file",f);
        opts.forEach(opt=>body.append("analysis",opt));
        try {
          if (f.size>3*1024*1024) throw new Error("Limit 3 MiB per file.");
          items[i]=await post("/api/analyse",body);
        } catch (err) { items[i]={filename:f.name,error:err.message}; }
        $("status").textContent=(++done)+" of "+files.length+" finished";
      }
    }
    try {
      await Promise.all(Array.from({length:Math.min(4,files.length)},work));
      display(items,opts);
      const count=items.filter(x=>!x.error).length;
      $("status").textContent=count+" of "+files.length+" analysed in "+fmt((performance.now()-start)/1000)+" s";
      $("results").scrollIntoView({block:"start"});
    } finally { busy=false; controls.forEach(x=>x.disabled=false); }
  };
}
