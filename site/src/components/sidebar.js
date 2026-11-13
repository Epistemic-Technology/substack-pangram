// Dock page-specific controls in the left sidebar, under the active page's entry. The table of contents is
// moved there by a small script in the site head (observablehq.config.js); pages with a topic selector call
// dock() with it so the control sits above the contents and stays in view while the page scrolls.
export function dockContainer() {
  const li = document.querySelector("#observablehq-sidebar .observablehq-link-active");
  if (!li) return null;
  let d = li.querySelector(":scope > .sidebar-dock");
  if (!d) {
    d = document.createElement("div");
    d.className = "sidebar-dock";
    li.appendChild(d);
  }
  return d;
}

export function dock(node, {first = true} = {}) {
  const d = dockContainer();
  if (!d) return node;   // no sidebar (narrow layouts before the drawer exists): leave the node in the page
  if (first) d.prepend(node); else d.appendChild(node);
  return null;
}
