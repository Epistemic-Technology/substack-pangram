// Observable Framework configuration for the companion site. Data files in src/data/*.json are produced
// by `uv run substack-pangram export`.
export default {
  title: "AI on Substack: a survey",
  pages: [
    {name: "Overview", path: "/"},
    {name: "Comparisons", open: true, pages: [
      {name: "Overview", path: "/comparisons"},
      {name: "Posts: length, engagement, titles", path: "/compare-posts"},
      {name: "Text features", path: "/compare-text"},
      {name: "Judged features", path: "/compare-judged"},
      {name: "Topic", path: "/compare-topic"},
      {name: "Publications", path: "/compare-publications"}
    ]},
    {name: "Methods", path: "/methods"},
    {name: "Statistical glossary", path: "/glossary"}
  ],
  head: '<script type="module">addEventListener("DOMContentLoaded", () => { const toc = document.querySelector("#observablehq-toc"); const sb = document.querySelector("#observablehq-sidebar"); if (!toc || !sb) return; let d = sb.querySelector(":scope > .sidebar-dock"); if (!d) { d = document.createElement("div"); d.className = "sidebar-dock"; const t = document.createElement("div"); t.className = "dock-title"; t.textContent = [...sb.querySelectorAll(".observablehq-link-active a")].pop()?.textContent?.trim() ?? document.title.split(" | ")[0]; d.appendChild(t); sb.appendChild(d); } const tocc = toc.cloneNode(true); toc.remove(); d.appendChild(tocc); const links = [...tocc.querySelectorAll(".observablehq-secondary-link")]; const main = document.querySelector("#observablehq-main"); const headings = [...main.querySelectorAll(tocc.dataset.selector)]; const update = () => { if (!headings.length) return; let pick = headings[0]; const atBottom = scrollY + innerHeight >= document.documentElement.scrollHeight - 2; if (atBottom) pick = headings[headings.length - 1]; else for (const h of headings) { if (h.getBoundingClientRect().top <= 120) pick = h; else break; } const hash = pick.querySelector("a[href]")?.hash ?? "#" + pick.id; for (const l of links) l.classList.toggle("observablehq-secondary-link-active", l.querySelector("a[href]")?.hash === hash); }; const schedule = () => requestAnimationFrame(update); addEventListener("scroll", schedule, {passive: true}); addEventListener("resize", schedule); addEventListener("hashchange", schedule); setTimeout(update, 50); setTimeout(update, 1500); });</script><link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><circle cx=%2250%22 cy=%2250%22 r=%2240%22 fill=%22%23eb6834%22/></svg>">',
  root: "src",
  theme: ["air", "near-midnight"],
  toc: {label: "", show: true},
  sidebar: true,
  pager: false,
  footer: "Data and code: github.com/Epistemic-Technology/substack-pangram. No post or publication is named or linked: the study is anonymous by design. Detection results are Substack's own, as served to readers; see Methods.",
  search: false,
  style: "style.css"
};
