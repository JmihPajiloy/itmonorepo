// Редактируемый титульный лист по образцу ПАСЗИ № 2.
// В отличие от сохранённого PDF, авторы, тема и преподаватель задаются явно.
#import "itmo-signed-title-page.typ": signature-field

#let itmo-lab-title-page(discipline, number, title, authors, group, year, instructor) = page(
  paper: "a4",
  margin: (left: 30mm, right: 15mm, top: 20mm, bottom: 20mm),
  footer: none,
)[
  #set text(font: "Times New Roman", size: 12pt, lang: "ru")
  #set par(justify: false, first-line-indent: 0pt, spacing: 0pt, leading: 3pt)

  #place(top + center)[
    #align(center)[
      *Министерство науки и высшего образования Российской Федерации* \
      ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ АВТОНОМНОЕ ОБРАЗОВАТЕЛЬНОЕ \
      УЧРЕЖДЕНИЕ ВЫСШЕГО ОБРАЗОВАНИЯ \
      *НАЦИОНАЛЬНЫЙ ИССЛЕДОВАТЕЛЬСКИЙ УНИВЕРСИТЕТ ИТМО*
    ]
  ]
  #place(top + center, dy: 26.5mm)[*Факультет безопасности информационных технологий*]
  #place(top + center, dy: 41.2mm)[*Дисциплина:*]
  #place(top + center, dy: 51.8mm)[«#discipline»]
  #place(top + center, dy: 73.1mm)[*ОТЧЁТ ПО ЛАБОРАТОРНОЙ РАБОТЕ №#number*]
  #place(top + center, dy: 83.6mm, block(width: 100%, align(center)[«#title»]))

  #place(top + right, dy: 115.2mm)[
    #if authors.len() > 1 [*Выполнили:*] else [*Выполнил:*]
  ]
  #for (index, author) in authors.enumerate() {
    place(top + right, dy: 125.7mm + index * 28mm)[#author, студент группы #group]
    place(top + right, dy: 139mm + index * 28mm,
      signature-field([подпись], signed: false),
    )
  }

  #if instructor != none {
    let teacher-top = 125.7mm + authors.len() * 28mm
    place(top + right, dy: teacher-top)[*Проверил:*]
    place(top + right, dy: teacher-top + 10mm)[#instructor]
    place(top + right, dy: teacher-top + 22mm,
      signature-field([отметка о выполнении], signed: false),
    )
    place(top + right, dy: teacher-top + 42mm,
      signature-field([подпись], signed: false),
    )
  }

  #place(bottom + center, stack(
    spacing: 13pt,
    [Санкт-Петербург],
    [#year г.],
  ))
]
