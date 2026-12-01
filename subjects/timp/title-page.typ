#import "../../templates/itmo-signed-title-page.typ": itmo-signed-title-page

#let timp-title-page(number, title, student, group, year, instructor: none) = itmo-signed-title-page(
  "Технологии и методы программирования",
  [ОТЧЁТ ПО ЛАБОРАТОРНОЙ РАБОТЕ №~#number],
  title,
  student,
  group,
  year,
  instructor: instructor,
)
