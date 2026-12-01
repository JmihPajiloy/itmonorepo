#import "../../templates/title-page.typ": title-page as itmo-title-page

#let title-page(number, title, student, instructor: none, ..options) = itmo-title-page(
  "Информационная безопасность баз данных",
  number,
  title,
  student,
  instructor,
  ..options,
)
