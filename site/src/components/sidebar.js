// Page-specific controls in the left sidebar: a panel at the bottom of the navigation, titled with the page's
// name, holding the topic selector (pages that have one) and the table of contents (moved there by the head
// script in observablehq.config.js). Docking is keyed, so a re-run of a code block replaces rather than adds.
export function dockContainer() {
  const sb = document.querySelector("#observablehq-sidebar");
  if (!sb) return null;
  let d = sb.querySelector(":scope > .sidebar-dock");
  if (!d) {
    d = document.createElement("div");
    d.className = "sidebar-dock";
    const title = document.createElement("div");
    title.className = "dock-title";
    title.textContent = `This page: ${sb.querySelector(".observablehq-link-active a")?.textContent?.trim() ?? document.title.split(" | ")[0]}`;
    d.appendChild(title);
    sb.appendChild(d);
  }
  return d;
}

export function dock(node, {key = "control"} = {}) {
  const d = dockContainer();
  if (!d) return node;   // no sidebar: leave the node in the page
  node.dataset.dockKey = key;
  const old = d.querySelector(`[data-dock-key="${key}"]`);
  if (old) old.replaceWith(node);
  else {
    const toc = d.querySelector("#observablehq-toc");
    if (toc) d.insertBefore(node, toc); else d.appendChild(node);
  }
  return null;
}
