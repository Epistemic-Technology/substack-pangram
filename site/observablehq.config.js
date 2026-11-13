// Observable Framework configuration for the companion site. Data files in src/data/*.json are produced
// by `uv run substack-pangram export`.
export default {
  title: "AI on Substack: a census",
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
    {name: "By publication", path: "/publications"},
    {name: "Browse posts", path: "/posts"},
    {name: "Methods", path: "/methods"},
    {name: "Statistical glossary", path: "/glossary"}
  ],
  head: '<script type="module">addEventListener("DOMContentLoaded", () => { const toc = document.querySelector("#observablehq-toc"); const li = document.querySelector("#observablehq-sidebar .observablehq-link-active"); if (!toc || !li) return; let d = li.querySelector(":scope > .sidebar-dock"); if (!d) { d = document.createElement("div"); d.className = "sidebar-dock"; li.appendChild(d); } d.appendChild(toc); });</script><link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><circle cx=%2250%22 cy=%2250%22 r=%2240%22 fill=%22%23eb6834%22/></svg>">',
  root: "src",
  theme: ["air", "near-midnight"],
  toc: {label: "On this page", show: true},
  sidebar: true,
  pager: false,
  footer: "Data and code: github.com/Epistemic-Technology/substack-pangram. Posts are linked, never reproduced. Detection results are Substack's own, as served to readers; see Methods.",
  search: false,
  style: "style.css"
};
