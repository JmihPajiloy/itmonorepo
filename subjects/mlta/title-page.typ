#import "../../templates/itmo-signed-title-page.typ": itmo-signed-title-page

#let mlta-title-page(number, title, student, group, year, instructor: none) = itmo-signed-title-page(
  "Математическая логика и теория алгоритмов",
  [ОТЧЁТ ПО ПРАКТИЧЕСКОЙ РАБОТЕ №~#number],
  title,
  student,
  group,
  year,
  instructor: instructor,
)
