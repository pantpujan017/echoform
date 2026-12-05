document.querySelector("button").onclick = () => window.echoform.postMessage("button");
function insertDictation(text) {
    const box = document.querySelector("textarea");
    box.value = text;
    box.focus();
    box.setSelectionRange(text.length, text.length);
    document.querySelector("[role=log]").textContent = "Test answer received.";
    document.querySelector("[role=status]").textContent = "Ready.";
    window.echoform.postMessage(box.value);
}
document.addEventListener("keydown", event => {
    if (event.ctrlKey && event.key.toLowerCase() === "n") {
        event.preventDefault();
        window.echoform.postMessage("new_chat");
    }
});
window.addEventListener("load", () => window.echoform.postMessage(navigator.userAgent));
