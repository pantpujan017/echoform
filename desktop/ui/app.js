"use strict";
const el = id => document.getElementById(id);
const demo = new URLSearchParams(location.search).has("demo");
const narrow = matchMedia("(max-width:999px)");
let rail = !narrow.matches, page = 0, state = {}, turns = [], chatId, controls = [], chosen = -1;
let lastRequest, preferences, startedAt = 0;
setInterval(()=>{if(state.busy)el("elapsed").textContent=Math.floor((Date.now()-startedAt)/1000)+" seconds";},1000);
function button(label, action) {
    const b = document.createElement("button"); b.type = "button";
    b.textContent = label; b.onclick = action; return b;
}
function send(type, extra = {}) {
    if (demo) return simulate(type, extra);
    if (window.echoform) window.echoform.postMessage(JSON.stringify({type,...extra}));
}
function layout(focus) {
    el("rail").hidden = !rail;
    el("history").setAttribute("aria-expanded", String(rail));
    for (const [i,id] of ["askPage","windowPage"].entries()) {
        const panel=el(i?"windowPanel":"askPanel");
        if(narrow.matches){panel.setAttribute("role","tabpanel");panel.setAttribute("aria-labelledby",i?"windowTab":"askTab");}
        else{panel.removeAttribute("role");panel.removeAttribute("aria-labelledby");}
        el(id).hidden = narrow.matches && i !== page;
        const tab = el(i ? "windowTab":"askTab"); tab.tabIndex = i === page ? 0 : -1;
        tab.setAttribute("aria-selected", String(i === page));
    }
    if (focus==="controls") (el("controls").querySelector("button")||el("filter")).focus();
    else if (focus) el(focus).focus();
}
function openPage(i, focus) { page = i; layout(focus); }
el("askTab").onclick = () => openPage(0,"askTab");
el("windowTab").onclick = () => openPage(1,"windowTab");
el("tabs").onkeydown = e => {
    if (["ArrowRight","ArrowLeft","Home","End"].includes(e.key)) {
        e.preventDefault(); const i = e.key==="Home"?0:e.key==="End"?1:1-page;
        openPage(i,i?"windowTab":"askTab");
    }
};
narrow.onchange = () => { rail = !narrow.matches; layout(); };
el("history").onclick = () => { rail = !rail; layout(rail?"rail":null); if(rail) el("rail").querySelector("button").focus(); };
el("find").onclick = () => openPage(1,"filter");
function append(turn,index) {
    if (!Array.isArray(turn) || typeof turn[1]!=="string") return;
    const [speaker,text,source] = turn, article = document.createElement("article");
    const name = document.createElement("span"); name.textContent = speaker;
    if(speaker==="You") article.className="user";
    else if(source) {name.className = source==="windows"?"tag win":"tag"; name.textContent=source==="windows"?"From Windows":"AI estimate";}
    article.append(name);
    for (const block of text.split(/\n\s*\n/)) {
        const lines=block.split("\n");
        const list=lines.every(line=>/^[-*]\s+/.test(line));
        const group=document.createElement(list?"ul":"p");
        for(const line of list?lines:[block]){
            const item=list?document.createElement("li"):group;
            for(const part of (list?line.replace(/^[-*]\s+/,""):line).split(/(\*\*[^*]+\*\*)/)){
                if(part.startsWith("**")&&part.endsWith("**")&&part.length>4){
                    const strong=document.createElement("strong");strong.textContent=part.slice(2,-2);item.append(strong);
                }else item.append(document.createTextNode(part));
            }
            if(list)group.append(item);
        }
        article.append(group);
    }
    if(speaker!=="You") article.append(button("Read aloud",()=>send("read_answer",{index})),button("Copy",()=>send("copy_answer",{index})));
    el("log").append(article);
}
function messages(data) {
    if(!Array.isArray(data.turns)) return;
    const reading=el("reading"), follow=reading.scrollHeight-reading.scrollTop-reading.clientHeight<48;
    const replace=chatId!==data.id || turns.length>data.turns.length || turns.some((row,i)=>JSON.stringify(row)!==JSON.stringify(data.turns[i]));
    if(replace){el("log").replaceChildren();turns=[];}
    chatId=data.id;
    data.turns.slice(turns.length).forEach((turn,i)=>append(turn,turns.length+i));
    turns=data.turns; el("welcome").hidden=!!(turns.length||state.captured);
    if(follow) reading.scrollTop=reading.scrollHeight;
}
function drawControls() {
    const list=el("controls"), query=el("filter").value.toLowerCase();list.replaceChildren();
    controls.forEach((label,index)=>{if(!label.toLowerCase().includes(query))return;
        const b=button(label,()=>send("select_control",{index}));b.dataset.index=index;
        b.setAttribute("aria-current",String(index===chosen));list.append(b);
    });
}
el("filter").oninput=drawControls;
function update(s) {
    const capturedBefore=state.captured;
    if(s.busy&&!state.busy){startedAt=Date.now();el("elapsed").textContent="0 seconds";}
    el("elapsed").hidden=!s.busy;state=s;
    document.documentElement.className="scale"+s.scale;
    document.body.classList.toggle("busy",!!s.busy);document.body.classList.toggle("listening",!!s.listening);
    el("log").setAttribute("aria-live",s.mode==="reader"?"polite":"off");
    el("status").setAttribute("aria-live",s.mode==="reader"?"polite":"off");
    el("error").setAttribute("aria-live",s.mode==="reader"?"assertive":"off");
    const title=s.captured?s.title+" · "+s.count+(s.count===1?" control":" controls"):"No window captured";
    el("source").textContent=title;el("contextName").textContent=title;
    el("context").hidden=el("quick").hidden=!s.captured;
    el("welcome").hidden=!!(turns.length||s.captured);
    document.querySelectorAll("[data-quick]").forEach(b=>b.setAttribute("aria-disabled",String(!s.captured||s.busy||s.listening)));
    document.querySelector('[data-quick="changes"]').hidden=!s.previous;
    el("mic").textContent=s.listening?"Stop listening":"Ask by voice";
    el("mic").disabled=s.busy;el("send").textContent=s.busy?"Stop":"Ask";el("send").disabled=s.listening;
    if(s.captured&&!capturedBefore) openPage(0,"message");
}
function status(text) {
    const err=text.startsWith("Error:");
    el("error").textContent=err&&!turns.some(row=>row[1]===text)?text:"";
    el("status").textContent=err||turns.some(row=>row[1]===text)?"":text;
    el("retry").hidden=!err;
}
function receive(m) {
    if(!m||typeof m!=="object")return;
    const validRows = rows => Array.isArray(rows) && rows.every(row=>Array.isArray(row));
    if (m.type==="state" && (typeof m.captured!=="boolean" || !Number.isInteger(m.scale))) return;
    if (m.type==="chats" && !validRows(m.rows)) return;
    if (m.type==="messages" && !validRows(m.turns)) return;
    if (m.type==="controls" && (!Array.isArray(m.rows)||!m.rows.every(v=>typeof v==="string"))) return;
    if (["draft","status","read"].includes(m.type) && typeof m.text!=="string") return;
    if (m.type==="settings" && !validRows(m.fields)) return;
    switch(m.type){
    case "state":update(m);break;
    case "messages":messages(m);break;
    case "chats":
        if(!Array.isArray(m.rows))return;
        el("chats").replaceChildren(...m.rows.map(([id,title])=>{
            const b=button(title,()=>{send("select_chat",{id});if(narrow.matches)rail=false;openPage(0,"message");});
            b.setAttribute("aria-current",String(id===m.id));return b;
        }));break;
    case "controls":{
        const focused=document.activeElement.dataset.index;
        controls=m.rows;chosen=m.index;drawControls();el("caption").textContent=m.caption;
        el("show").disabled=chosen<0;
        if(focused!==undefined)el("controls").querySelector('[data-index="'+chosen+'"]')?.focus();break;}
    case "preview":
        for(const id of ["preview","thumb"]){const img=el(id);img.hidden=!m.url;if(m.url?.startsWith("data:image/png;base64,"))img.src=m.url;else img.removeAttribute("src");}break;
    case "draft":el("message").value=m.text;break;
    case "status":status(m.text);break;
    case "settings":settings(m);break;
    case "read":el("status").textContent="";requestAnimationFrame(()=>{el("status").textContent=m.text;});break;
    case "focus":openPage(m.page,m.id);break;
    case "history":el("history").click();break;
    default:console.warn("Unknown message type");
    }
}
window.echoformReceive=receive;
function settings(m){
    preferences=m; const fields=el("fields");fields.replaceChildren();
    el("prefs").querySelector("h2").textContent=m.first?"How should Echoform speak answers?":"Settings";
    for(const [key,label,options,current] of m.fields){
        const wrap=document.createElement("label");wrap.textContent=label;
        const select=document.createElement("select");select.name=key;
        for(const [value,title] of options)select.add(new Option(title,String(value)));
        select.value=String(current);wrap.append(select);fields.append(wrap);
    }
    if(!m.first){fields.append(button("Hear a sample",()=>send("sample",{values:Object.fromEntries(new FormData(el("prefs")))})),button("Delete all chats…",()=>send("delete_all")));
        const note=document.createElement("p");note.textContent="Chats stay on this PC. Screenshots stay in memory.";fields.append(note);}
    if(!el("dialog").open)el("dialog").showModal();
}
el("prefs").onsubmit=e=>{e.preventDefault();send("save_settings",{values:Object.fromEntries(new FormData(e.target))});el("dialog").close();};
el("cancel").onclick=()=>el("dialog").close();
el("dialog").onclose=()=>{if(preferences?.first)send("first_done");};
el("settings").onclick=()=>send("open_settings");
function ask(){
    if(state.busy)return send("stop");
    const text=el("message").value.trim();if(!text)return;
    lastRequest=["ask",{text}];send(...lastRequest);
}
el("send").onclick=ask;
el("retry").onclick=()=>lastRequest?send(...lastRequest):send("open_settings");
document.addEventListener("click",e=>{
    const b=e.target.closest("button");if(!b||b.getAttribute("aria-disabled")==="true")return;
    if(b.dataset.action)send(b.dataset.action);
    if(b.dataset.quick){lastRequest=["quick_action",{action:b.dataset.quick}];send(...lastRequest);}
});
el("message").oninput=()=>send("draft",{text:el("message").value});
document.addEventListener("keydown",e=>{
    if(e.isComposing||el("dialog").open)return;
    if(e.target===el("message")&&e.key==="Enter"&&!e.shiftKey){e.preventDefault();ask();return;}
    const key=(e.ctrlKey?"Ctrl+":"")+(e.shiftKey?"Shift+":"")+e.key.toLowerCase();
    const actions={"Ctrl+n":"new_chat","Ctrl+h":"history","Ctrl+l":"message","Ctrl+1":"message","Ctrl+2":"filter","Ctrl+3":"caption","Ctrl+f":"filter","Ctrl+,":"open_settings","Ctrl+Shift+m":"dictate","Ctrl+Shift+ ":"command","escape":"stop","f1":"help","f2":"rename_chat","Ctrl+=":"larger","Ctrl++":"larger","Ctrl+Shift++":"larger","Ctrl+-":"smaller","Ctrl+0":"reset"};
    let action=actions[key];if(key==="delete"&&el("rail").contains(e.target))action="delete_chat";
    if(!action)return;e.preventDefault();e.stopPropagation();
    if(["message","filter","caption"].includes(action))openPage(action==="message"?0:1,action);
    else if(action==="history")el("history").click();else send(action);
});
const demoState={captured:true,title:"Notepad — Untitled",count:3,scale:0,mode:"off"};
const example=[["You","Where is the Save button?",null],["Echoform","Open the File menu in the upper left of the window, then choose Save.","windows"]];
function scenario(name){
    const captured=!["Welcome","Starting"].includes(name);
    update({...demoState,captured,busy:name==="Thinking",listening:name==="Listening",previous:captured});
    messages({id:1,turns:captured?example:[]});
    receive({type:"chats",rows:[[1,"Notepad"],[2,"Checkout"]],id:1});
    receive({type:"controls",rows:captured?["File, menu item","Save, button","Search · AI estimate"]:[],index:captured?0:-1,caption:captured?"File. Upper left of the window.":"Capture a window to see its controls."});
    for(const id of ["preview","thumb"]){el(id).hidden=!captured;if(captured)el(id).src="demo-window.png";}
    status(({Thinking:"Thinking on this PC… 12 seconds.",Starting:"Getting the local AI ready. This can take up to a minute the first time.",Listening:"Listening. Speak your question.",Error:"Error: No clear speech was received. Check your microphone.",Stopped:"Stopped.",Countdown:"Switch to your window. Capturing in 3."})[name]||"Ready.");
}
function simulate(type,m){
    if(type==="open_settings")settings({fields:[["sizeIndex","Text size",["100%","125%","150%","200%"].map((x,i)=>[i,x]),demoState.scale]]});
    else if(type==="save_settings"){demoState.scale=Number(m.values.sizeIndex);update({...state,scale:demoState.scale});}
    else if(type==="select_control"){chosen=m.index;drawControls();}
    else if(type==="ask"){messages({id:1,turns:[...turns,["You",m.text,null],["Echoform","This is a demonstration answer.","ai"]]});el("message").value="";}
    else if(type==="remove_capture"||type==="new_chat")scenario("Welcome");
    else if(type==="capture"||type==="quick_action")scenario("Captured");
    else if(type==="stop")scenario("Stopped");else if(type==="dictate")scenario("Listening");
}
layout();
if(demo){document.body.classList.add("demo");el("demoTools").hidden=false;
    for(const name of ["Captured","Welcome","Thinking","Starting","Listening","Error","Stopped","Countdown"])el("scenario").add(new Option(name));
    el("scenario").onchange=()=>scenario(el("scenario").value);scenario("Captured");
}else send("ready");
el("capture").focus();
