const byId = id => document.getElementById(id);
const statusLine = byId("status");
const errorLine = byId("error");
const storageKey = "echoform.labels.v1";

function report(message, error = false) {
  statusLine.textContent = error ? "" : message;
  errorLine.textContent = error ? message : "";
}

function entries() {
  return JSON.parse(localStorage.getItem(storageKey) || "[]");
}

function save(record) {
  const others = entries().filter(item =>
    item.screen_id !== record.screen_id || item.control_id !== record.control_id);
  localStorage.setItem(storageKey, JSON.stringify([record, ...others]));
}

function showLibrary() {
  const list = byId("entries");
  const records = entries();
  if (!records.length) {
    list.textContent = "Your library is empty. Save a reviewed label from the workspace.";
  }
  records.forEach(record => {
    const form = document.createElement("form");
    form.className = "entry";
    const label = document.createElement("label");
    label.textContent = record.screen_id + " / " + record.control_id;
    const field = document.createElement("input");
    field.required = true;
    field.maxLength = 200;
    field.value = record.label;
    label.append(field);
    const submit = document.createElement("button");
    submit.textContent = "Save changes";
    form.append(label, submit);
    form.onsubmit = event => {
      event.preventDefault();
      if (!field.value.trim()) return report("Enter a label before saving.", true);
      try {
        save({...record, label: field.value.trim()});
        report("Saved " + field.value.trim() + ".");
      } catch { report("Your browser could not save the change.", true); }
    };
    list.append(form);
  });
}

function workspace() {
  const form = byId("recognize");
  const image = byId("image");
  const review = byId("review");
  let version = 0;
  let result;
  let previewURL;
  function reset() {
    version++;
    review.hidden = true;
    byId("waiting").hidden = false;
    result = null;
    report("");
  }
  form.oninput = reset;
  image.onchange = () => {
    reset();
    if (previewURL) URL.revokeObjectURL(previewURL);
    const file = image.files[0];
    const preview = byId("preview");
    preview.hidden = !file;
    byId("placeholder").hidden = !!file;
    if (file) {
      previewURL = URL.createObjectURL(file);
      preview.src = previewURL;
    }
  };
  for (const button of document.querySelectorAll("[data-sample]")) {
    button.onclick = async () => {
      reset();
      const ticket = version;
      const name = button.dataset.sample;
      try {
        const response = await fetch("/static/" + name + ".png");
        if (!response.ok) throw Error();
        const blob = await response.blob();
        if (version !== ticket) return;
        const transfer = new DataTransfer();
        transfer.items.add(new File([blob], name + ".png", {type:"image/png"}));
        image.files = transfer.files;
        image.onchange();
        report(name + " sample selected.");
      } catch { report("Choose an image from your computer to continue.", true); }
    };
  }
  form.onsubmit = async event => {
    event.preventDefault();
    reset();
    const ticket = version;
    report("Checking the icon.");
    try {
      const response = await fetch(form.action, {method:"POST", body:new FormData(form)});
      const data = await response.json();
      if (ticket !== version) return;
      if (!response.ok) throw Error(data.error);
      result = data;
      byId("caption").value = data.label === "unknown" ? "" : data.label;
      byId("context").textContent = data.screen_id + " / " + data.control_id;
      review.hidden = false;
      byId("waiting").hidden = true;
      report(data.label === "unknown" ? "Unknown icon. Enter a label to save it." : "Suggested label: " + data.label);
    } catch (error) {
      if (ticket === version) report(error.message || "Could not reach the local server.", true);
    }
  };
  review.onsubmit = event => {
    event.preventDefault();
    const label = byId("caption").value.trim();
    if (!label) return report("Enter a label before saving.", true);
    try {
      save({...result, label});
      report("Saved " + label + " to your library.");
    } catch { report("Your browser could not save this label.", true); }
  };
  byId("listen").hidden = !("speechSynthesis" in window);
  byId("listen").onclick = () => {
    const value = byId("caption").value.trim();
    if (!value) return report("Enter a label to hear it.", true);
    speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(value);
    utterance.onerror = () => report("Speech playback is unavailable in this browser.", true);
    speechSynthesis.speak(utterance);
  };
}
if (byId("recognize")) workspace();
else {
  try { showLibrary(); }
  catch { report("Your browser could not load the saved labels.", true); }
}

