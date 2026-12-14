import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
import { classNames } from "../util/lang"
// @ts-ignore
import script from "./scripts/panelToggle.inline"
import style from "./styles/panelToggle.scss"

// Header buttons that show or hide a side panel so the content can use its
// width. The left panel holds the title, search and Explorer; the right panel
// holds Graph View, Table of Contents and Backlinks. quartz.ts puts the left
// button at the start of every page header and the right button at its end.
export type Side = "left" | "right"

interface Options {
  side: Side
}

// The divider marks the panel's edge; the chevron points where the panel goes.
const icons: Record<Side, { divider: number; close: string; open: string }> = {
  left: { divider: 9, close: "16,9 13,12 16,15", open: "13,9 16,12 13,15" },
  right: { divider: 15, close: "8,9 11,12 8,15", open: "11,9 8,12 11,15" },
}

export default ((opts: Options) => {
  const { side } = opts
  const icon = icons[side]
  const PanelToggle: QuartzComponent = ({ displayClass }: QuartzComponentProps) => (
    <button
      class={classNames(displayClass, "panel-toggle", side)}
      data-side={side}
      aria-label={`Hide ${side} panel`}
      title={`Hide ${side} panel`}
      aria-expanded="true"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
      >
        <rect x="3" y="4" width="18" height="16" rx="2" />
        <line x1={icon.divider} y1="4" x2={icon.divider} y2="20" />
        <polyline class="close" points={icon.close} />
        <polyline class="open" points={icon.open} />
      </svg>
    </button>
  )

  // Restore both saved states before the page is drawn, so no panel flashes.
  // Both buttons share this text and the script, so Quartz includes them once.
  PanelToggle.beforeDOMLoaded = `for (const side of ["left", "right"]) document.documentElement.setAttribute(side + "-panel", localStorage.getItem(side + "-panel") === "hidden" ? "hidden" : "shown")`
  PanelToggle.afterDOMLoaded = script
  PanelToggle.css = style
  return PanelToggle
}) satisfies QuartzComponentConstructor<Options>
