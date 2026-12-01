// По титульным листам первой работы по компьютерным сетям и МЛТА.
#let signature-field(label, signed: false) = block(width: 49mm)[
  #if signed {
    place(top + center, dx: 7pt, dy: -25.6pt,
      image("itmo-student-signature.svg", width: 58.2pt, alt: "Подпись студента"),
    )
  }
  #align(center, stack(
    spacing: 2pt,
    line(length: 100%, stroke: 0.5pt),
    text(size: 8pt)[(#label)],
  ))
]

#let itmo-signed-title-page(
  discipline,
  work-heading,
  title,
  student,
  group,
  year,
  instructor: none,
  performer-label: [Выполнил:],
) = page(
  paper: "a4",
  margin: (left: 30mm, right: 15mm, top: 26.9mm, bottom: 22.4mm),
  footer: none,
)[
  #set text(font: "Times New Roman", size: 12pt, lang: "ru")
  #set par(justify: false, first-line-indent: 0pt, spacing: 0pt, leading: 6.9pt)

  #align(center, stack(
    [
      *Министерство науки и высшего образования Российской Федерации* \
      ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ АВТОНОМНОЕ ОБРАЗОВАТЕЛЬНОЕ \
      УЧРЕЖДЕНИЕ ВЫСШЕГО ОБРАЗОВАНИЯ \
      *НАЦИОНАЛЬНЫЙ ИССЛЕДОВАТЕЛЬСКИЙ УНИВЕРСИТЕТ ИТМО*
    ],
    28pt,
    [*Факультет безопасности информационных технологий*],
    34pt,
    [*Дисциплина:*],
    13pt,
    [«#discipline»],
    33pt,
    strong(work-heading),
    12pt,
    [«#title»],
  ))

  #v(33pt)
  #align(right, stack(
    strong(performer-label),
    13pt,
    [#student, студент группы #group],
    29pt,
    signature-field([подпись], signed: student == "Шибаев Иван Дмитриевич"),
    ..if instructor != none { (
      23pt,
      [*Проверил:*],
      12pt,
      instructor,
      35pt,
      signature-field([отметка о выполнении]),
      38pt,
      signature-field([подпись]),
    ) } else { () },
  ))

  #place(bottom + center, stack(
    spacing: 12pt,
    [Санкт-Петербург],
    [#year г.],
  ))
]
