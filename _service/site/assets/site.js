// Шапка сайта, настройки чтения и окно поиска поверх Pagefind: сам индекс строит build.py, части индекса загружаются по мере надобности.
(() => {
  const root = new URL("..", document.currentScript.src);
  // Без служебных слов «что делать при ожоге» ищет ожог, а не слово «делать».
  const STOP = new Set("а без бы в во где для до если и из или к как ко ли мне мой моя на не ни но о об от по под при с со то у уже что чтобы это я делать нужно надо можно".split(" "));
  const clean = (term) => {
    const words = term.toLowerCase().split(/\s+/).filter(Boolean);
    const rest = words.filter((w, i) => !STOP.has(w) || (i === words.length - 1 && words.length === 1));
    return (rest.length ? rest : words).join(" ");
  };
  const load = (tag, props) => new Promise((resolve, reject) => {
    document.head.append(Object.assign(document.createElement(tag), props, { onload: resolve, onerror: reject }));
  });

  const dialog = document.createElement("dialog");
  dialog.className = "site-search";
  dialog.setAttribute("aria-label", "Поиск по книгам");
  dialog.innerHTML = '<button type="button" class="site-search__close">Закрыть</button><div></div>';
  let ready;
  // Старые Safari не знают <dialog>: там окно открывает и закрывает сам атрибут.
  const close = () => (dialog.close ? dialog.close() : dialog.removeAttribute("open"));
  const open = async () => {
    if (dialog.hasAttribute("open")) return;
    dialog.showModal ? dialog.showModal() : dialog.setAttribute("open", "");
    ready = ready || Promise.all([
      load("link", { rel: "stylesheet", href: new URL("pagefind/pagefind-ui.css", root).href }),
      load("script", { src: new URL("pagefind/pagefind-ui.js", root).href }),
    ]).then(() => new PagefindUI({
      element: dialog.lastElementChild, bundlePath: new URL("pagefind/", root).href,
      showImages: false, showSubResults: true, resetStyles: false, processTerm: clean,
    }));
    try {
      await ready;
      dialog.querySelector("input")?.focus();
    } catch {
      ready = undefined;
      dialog.lastElementChild.textContent = "Поиск не загрузился. Проверьте соединение и откройте его ещё раз.";
    }
  };
  // Снаружи закрывает только полный клик: выделяя запрос, мышь легко отпустить за краем окна.
  const outside = (e) => {
    const box = dialog.getBoundingClientRect();
    return e.target === dialog && (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom);
  };
  let pressedOutside = false;
  dialog.addEventListener("pointerdown", (e) => { pressedOutside = outside(e); });
  dialog.addEventListener("click", (e) => {
    if ((pressedOutside && outside(e)) || e.target.closest(".site-search__close, a")) close();
  });

  const button = document.createElement("button");
  button.type = "button";
  button.className = "site-header-button site-search-button";
  button.setAttribute("aria-label", "Поиск");
  button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9.5 3A6.5 6.5 0 0 1 16 9.5c0 1.61-.59 3.09-1.56 4.23l.27.27h.79l5 5-1.5 1.5-5-5v-.79l-.27-.27A6.52 6.52 0 0 1 9.5 16a6.5 6.5 0 0 1 0-13m0 2a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9"/></svg><span>Поиск</span>';
  button.addEventListener("click", open);
  document.addEventListener("keydown", (e) => {
    const typing = e.target.closest?.("input, textarea");
    if ((e.code === "Slash" && !typing && !e.ctrlKey && !e.altKey && !e.metaKey) || (e.code === "KeyK" && (e.ctrlKey || e.metaKey))) {
      e.preventDefault();
      open();
    }
    if (e.key === "Escape") {
      if (!dialog.close) close();
      if (!panel.hidden) { toggle(false); settings.focus(); }
    }
  });
  // Настройки чтения: хранит и применяет их скрипт из overrides/main.html, здесь только окошко.
  const FONTS = [
    ["system", "Системный"], ["inter", "Inter"], ["open-sans", "Open Sans"], ["pt-sans", "PT Sans"], ["andika", "Andika"],
    ["literata", "Literata"], ["pt-serif", "PT Serif"], ["lora", "Lora"], ["source-serif-4", "Source Serif"], ["merriweather", "Merriweather"],
  ];
  const SIZES = [85, 100, 115, 130, 150, 175];
  const choice = (name, title, options) => `<fieldset class="reading__${name}"><legend>${title}</legend><div class="reading__row">${options.map(([value, label]) =>
    `<label class="reading__${value}"><input type="radio" name="reading-${name}" value="${value}"><span>${label}</span></label>`).join("")}</div></fieldset>`;
  const slider = (name, title, min, max, step) => `<fieldset class="reading__slider reading__${name}"><legend><span>${title}</span><span></span></legend>
    <input type="range" name="reading-${name}" min="${min}" max="${max}" step="${step}" aria-label="${title}"></fieldset>`;
  // Ширина текста в rem, 34 принято за 100 %.
  const WIDEST = 60, NORMAL_WIDTH = 34;
  const SHOWN = { leading: (value) => String(value).replace(".", ","), width: (value) => `${Math.round(value / NORMAL_WIDTH * 100)} %` };
  // Ползунок кончается там, где кончается место на экране, иначе его конец ничего не менял бы.
  const widest = () => {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
    const columns = matchMedia("(min-width: 76.25em)").matches ? 26.6 : 14.5;
    return Math.min(WIDEST, Math.max(NORMAL_WIDTH, Math.floor(document.documentElement.clientWidth / rem - columns)));
  };
  const panel = document.createElement("div");
  panel.className = "reading";
  panel.id = "reading";
  panel.hidden = true;
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Настройки чтения");
  panel.innerHTML = `<fieldset><legend>Размер текста</legend><div class="reading__row">
      <button type="button" data-step="-1" aria-label="Уменьшить текст">А−</button><output aria-live="polite"></output><button type="button" data-step="1" aria-label="Увеличить текст">А+</button></div></fieldset>`
    + choice("font", "Шрифт", FONTS)
    + slider("leading", "Расстояние между строками", 1.2, 2.4, .1)
    + slider("width", "Ширина текста", 20, WIDEST, 1)
    + choice("theme", "Тема", [["auto", "Авто"], ["light", "Светлая"], ["dark", "Тёмная"]])
    + `<fieldset><legend>Свои цвета</legend><div class="reading__colors">${[["bg", "Фон"], ["fg", "Текст"], ["accent", "Шапка"], ["link", "Ссылки"]].map(([name, label]) =>
      `<label><input type="color" data-color="${name}">${label}</label>`).join("")}</div>
      <p class="reading__warning" role="status" hidden></p></fieldset>`
    + '<button type="button" class="reading__reset">Вернуть как было</button>';
  // Каждое название набрано своим шрифтом, маленькие файлы для этого делает fonts.py.
  panel.querySelectorAll(".reading__font label:not(.reading__system) span").forEach((name) => { name.style.fontFamily = `"Name ${name.textContent}"`; });
  const sizeIndex = () => Math.max(0, SIZES.indexOf(Number(reading.get().size)));
  // Поле выбора цвета понимает только #rrggbb, а в теме цвета бывают полупрозрачными: накладываем их на фон.
  const hex = (color, under = [255, 255, 255]) => {
    const [r, g, b, a = 1] = color.match(/[\d.]+/g).map(Number);
    return "#" + [r, g, b].map((c, i) => Math.round(c * a + under[i] * (1 - a)).toString(16).padStart(2, "0")).join("");
  };
  const themeColors = () => {
    const body = getComputedStyle(document.body).backgroundColor;
    const text = getComputedStyle(document.querySelector(".md-content .md-typeset")).color;
    const header = getComputedStyle(document.querySelector(".md-header")).backgroundColor;
    return { bg: hex(body), fg: hex(text, body.match(/[\d.]+/g).map(Number)), accent: hex(header), link: getComputedStyle(document.body).getPropertyValue("--md-typeset-a-color").trim() };
  };
  const show = () => {
    const values = reading.get();
    panel.querySelectorAll("[type=radio]").forEach((input) => {
      const name = input.name.slice(8);
      input.checked = values[name] === input.value && !(name === "theme" && values.bg);
    });
    panel.querySelector("[name=reading-width]").max = widest();
    panel.querySelectorAll("[type=range]").forEach((input) => {
      const name = input.name.slice(8);
      input.value = values[name];
      const text = SHOWN[name](Number(input.value));
      input.closest("fieldset").querySelector("legend span:last-child").textContent = text;
      input.setAttribute("aria-valuetext", text);
    });
    const colors = themeColors();
    for (const name in colors) colors[name] = values[name] || colors[name];
    panel.querySelectorAll("[data-color]").forEach((input) => { input.value = colors[input.dataset.color]; });
    const warning = panel.querySelector(".reading__warning");
    warning.hidden = !(values.bg || values.fg) || reading.contrast(colors.fg, colors.bg) >= 3;
    warning.textContent = warning.hidden ? "" : "Текст на таком фоне плохо видно";
    panel.querySelector("output").textContent = `${SIZES[sizeIndex()]} %`;
    panel.querySelectorAll("[data-step]").forEach((b) => { b.disabled = !SIZES[sizeIndex() + Number(b.dataset.step)]; });
  };
  panel.addEventListener("input", (e) => {
    const { color } = e.target.dataset;
    if (color) reading.set({ [color]: e.target.value });
    else {
      const name = e.target.name.slice(8);
      // Готовая тема заменяет свои фон и текст: тёмный текст на тёмной теме не прочесть.
      reading.set({ [name]: e.target.value, ...(name === "theme" && { bg: "", fg: "" }) });
    }
    show();
  });
  panel.addEventListener("click", (e) => {
    const step = e.target.closest("[data-step]");
    if (step) reading.set({ size: String(SIZES[sizeIndex() + Number(step.dataset.step)]) });
    else if (e.target.closest(".reading__reset")) reading.set();
    else return;
    show();
  });
  const settings = document.createElement("button");
  settings.type = "button";
  settings.className = "site-header-button";
  settings.textContent = "Аа";
  settings.title = "Настройки чтения";
  settings.setAttribute("aria-label", "Настройки чтения");
  settings.setAttribute("aria-expanded", "false");
  settings.setAttribute("aria-controls", panel.id);
  const toggle = (on) => {
    if (on) {
      show();
      panel.style.right = `${Math.max(8, document.documentElement.clientWidth - settings.getBoundingClientRect().right)}px`;
    }
    panel.hidden = !on;
    settings.setAttribute("aria-expanded", String(on));
  };
  settings.addEventListener("click", () => toggle(panel.hidden));
  // Закрываем по нажатию, а не по клику: ползунок можно отпустить и за краем окошка.
  document.addEventListener("pointerdown", (e) => {
    if (!panel.hidden && !panel.contains(e.target) && !settings.contains(e.target)) toggle(false);
  });

  const mount = () => {
    const header = document.querySelector(".md-header__inner");
    header.append(settings, button);
    document.body.append(dialog, panel);
    // Название сайта ведёт на главную: отдельной вкладки у неё нет.
    const title = header.querySelector(".md-header__topic:first-child .md-ellipsis");
    const home = Object.assign(document.createElement("a"), { href: root.href, textContent: title.textContent.trim() });
    title.textContent = "";
    title.append(home);
  };
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", mount) : mount();
})();
