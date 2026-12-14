// Show or hide the left panel (title, search, Explorer) and the right panel
// (Graph View, Table of Contents, Backlinks). Each choice is kept in
// localStorage, so it holds across pages and visits.
const SIDES = ["left", "right"] as const
type Side = (typeof SIDES)[number]

const key = (side: Side) => `${side}-panel`
const isHidden = (side: Side) => localStorage.getItem(key(side)) === "hidden"

function apply(side: Side, hidden: boolean) {
  document.documentElement.setAttribute(key(side), hidden ? "hidden" : "shown")
  const label = `${hidden ? "Show" : "Hide"} ${side} panel`
  for (const button of document.querySelectorAll(`.panel-toggle[data-side="${side}"]`)) {
    button.setAttribute("aria-expanded", String(!hidden))
    button.setAttribute("aria-label", label)
    button.setAttribute("title", label)
  }
}

function setup() {
  for (const side of SIDES) {
    // A page without this panel (a folder page has no right panel) does not
    // need its button.
    const panel = document.querySelector(`#quartz-body > .sidebar.${side}`)
    const empty = !panel || panel.childElementCount === 0
    document.documentElement.toggleAttribute(`${side}-panel-empty`, empty)
    apply(side, isHidden(side))
  }

  for (const button of document.querySelectorAll<HTMLElement>(".panel-toggle")) {
    const side = button.dataset.side as Side
    if (!SIDES.includes(side)) continue
    const toggle = () => {
      const hidden = !isHidden(side)
      localStorage.setItem(key(side), hidden ? "hidden" : "shown")
      apply(side, hidden)
    }
    button.addEventListener("click", toggle)
    window.addCleanup(() => button.removeEventListener("click", toggle))
  }
}

document.addEventListener("nav", setup)
