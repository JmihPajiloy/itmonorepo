#import "../../templates/title-page.typ": title-page as itmo-title-page
#import "../../templates/itmo-lab-title-page.typ": itmo-lab-title-page

#let paszi-title-page(number, title, authors, group, year, instructor) = itmo-lab-title-page(
  "Программно-аппаратные средства защиты информации",
  number,
  title,
  authors,
  group,
  year,
  instructor,
)

#let title-page(number, title, student, instructor: none, ..options) = itmo-title-page(
  "Программно-аппаратные средства защиты информации",
  number,
  title,
  student,
  instructor,
  ..options,
)
