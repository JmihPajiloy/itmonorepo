#import "@preview/modern-g7-32:0.2.0": gost
#import "/templates/comp-seti-title-page.typ": comp-seti-title-page

#show: gost.with(hide-title: true)

#comp-seti-title-page(
  2,
  "Анализ трафика компьютерных сетей утилитой Wireshark",
  2026,
)

#outline(depth: 2)

#include "report-core.typ"
#include "report-media.typ"

#bibliography("references.bib")
