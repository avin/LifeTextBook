// Шапка сайта и окно поиска поверх Pagefind: сам индекс строит build.py, части индекса загружаются по мере надобности.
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
  const open = async () => {
    if (dialog.open) return;
    dialog.showModal();
    ready ??= Promise.all([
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
  dialog.addEventListener("click", (e) => {
    if (e.target === dialog || e.target.closest(".site-search__close, a")) dialog.close();
  });

  const button = document.createElement("button");
  button.type = "button";
  button.className = "site-search-button";
  button.setAttribute("aria-label", "Поиск");
  button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9.5 3A6.5 6.5 0 0 1 16 9.5c0 1.61-.59 3.09-1.56 4.23l.27.27h.79l5 5-1.5 1.5-5-5v-.79l-.27-.27A6.52 6.52 0 0 1 9.5 16a6.5 6.5 0 0 1 0-13m0 2a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9"/></svg><span>Поиск</span>';
  button.addEventListener("click", open);
  document.addEventListener("keydown", (e) => {
    const typing = e.target.closest?.("input, textarea");
    if ((e.code === "Slash" && !typing && !e.ctrlKey && !e.altKey && !e.metaKey) || (e.code === "KeyK" && (e.ctrlKey || e.metaKey))) {
      e.preventDefault();
      open();
    }
  });
  const mount = () => {
    const header = document.querySelector(".md-header__inner");
    header.append(button);
    document.body.append(dialog);
    // Название сайта ведёт на главную: отдельной вкладки у неё нет.
    const title = header.querySelector(".md-header__topic:first-child .md-ellipsis");
    const home = Object.assign(document.createElement("a"), { href: root.href, textContent: title.textContent.trim() });
    title.replaceChildren(home);
  };
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", mount) : mount();
})();
