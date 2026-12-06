const form = document.getElementById("name-form");
const result = document.getElementById("name-result");
const button = form.querySelector("button");
const fields = form.elements;
let savedName = fields.name.value;
let savedAliases = fields.aliases.value;
let savedPinyin = fields.pinyin.value;

fields.name.addEventListener("input", () => {
  const name = fields.name.value.trim();
  if (name !== savedName) {
    if (fields.aliases.value === savedAliases) fields.aliases.value = "";
    if (fields.pinyin.value === savedPinyin) fields.pinyin.value = "";
  }
  document.getElementById("example-call").textContent = name ? `保存后可对鸭子说「${name}，你好」。` : "";
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  button.disabled = true;
  result.classList.remove("error");
  result.textContent = "正在保存…";
  try {
    const body = Object.fromEntries(new FormData(form));
    const response = await fetch("/api/console/persona", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
    });
    const info = await response.json();
    if (!response.ok) throw new Error(info.reason);
    savedName = fields.name.value = info.name;
    savedAliases = fields.aliases.value;
    savedPinyin = fields.pinyin.value;
    document.getElementById("current-name").textContent = info.name;
    button.textContent = info.applied ? "保存名字" : "重试启用新名字";
    result.classList.toggle("error", !info.applied);
    result.textContent = info.applied ? `已保存。可以叫它「${info.name}」了。` : info.reason;
  } catch (error) {
    result.classList.add("error");
    result.textContent = error.message || "保存失败，请重试。";
  } finally {
    button.disabled = false;
  }
});
