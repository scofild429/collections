import { loadQuartzConfig, loadQuartzLayout } from "./quartz/plugins/loader/config-loader"
import { PageTypeDispatcher } from "./quartz/plugins/pageTypes"
import { FullPageLayout } from "./quartz/cfg"
import PanelToggle from "./quartz/components/PanelToggle"

const config = await loadQuartzConfig()
export default config

// Add header buttons that show or hide the side panels on every page type:
// the left one at the start of the header, the right one at its end, with the
// other header items (reader mode) between them.
const leftPanelToggle = PanelToggle({ side: "left" })
const rightPanelToggle = PanelToggle({ side: "right" })
const withToggle = (layout: Partial<FullPageLayout>): Partial<FullPageLayout> => ({
  ...layout,
  header: [leftPanelToggle, ...(layout.header ?? []), rightPanelToggle],
})
const base = await loadQuartzLayout()
export const layout = {
  defaults: withToggle(base.defaults),
  byPageType: Object.fromEntries(
    Object.entries(base.byPageType).map(([type, pageLayout]) => [type, withToggle(pageLayout)]),
  ),
}

// loadQuartzConfig() renders pages with the layout from quartz.config.yaml.
// Swap in a renderer that uses the layout above.
const dispatcher = config.plugins.emitters.findIndex((e) => e.name === "PageTypeDispatcher")
if (dispatcher < 0) {
  throw new Error("quartz.ts: PageTypeDispatcher not found; check this file after a Quartz upgrade")
}
config.plugins.emitters[dispatcher] = PageTypeDispatcher(layout)
