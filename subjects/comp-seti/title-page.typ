#import "../../templates/itmo-signed-title-page.typ": itmo-signed-title-page

#let comp-seti-title-page(
  number,
  title,
  year,
  student: "Шибаев Иван Дмитриевич",
  group: "N3352",
  instructor: "Есипов Дмитрий Андреевич, к.т.н., доцент факультета БИТ",
) = itmo-signed-title-page(
  "Компьютерные сети",
  [ОТЧЕТ ПО ЛАБОРАТОРНОЙ РАБОТЕ №#number],
  title,
  student,
  group,
  year,
  instructor: instructor,
  performer-label: [Выполнили:],
)
