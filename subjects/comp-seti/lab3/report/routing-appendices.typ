#import "@preview/modern-g7-32:0.2.0": appendixes

#let wrap-command(command) = {
  let words = command.split(" ")
  let line = words.first()
  let lines = ()
  for word in words.slice(1) {
    if line.len() + word.len() + 1 <= 53 {
      line += " " + word
    } else {
      lines.push(line + " \\")
      line = "  " + word
    }
  }
  lines.push(line)
  lines.join("\n")
}

#let entries(variant, node, family: none) = {
  let node-prefix = "$ ip netns exec pc" + str(node) + " "
  let ip-prefix = if family == none { "ip -" } else { "ip -" + str(family) + " " }
  read("../artifacts/verification/commands-v" + str(variant) + ".txt").split("\n")
    .filter(line => line.starts-with(node-prefix + ip-prefix)
      and (line.contains(" route add ") or line.contains(" rule add ")))
    .map(line => wrap-command(line.slice(node-prefix.len())))
}

#let v2-listings(family) = {
  for node in range(1, 5) {
    if node > 1 { pagebreak() }
    heading(level: 2, outlined: false)[ПК#node]
    raw(entries(6, node, family: family).join("\n"), lang: "sh", block: true)
  }
}

#show: appendixes

= Маршруты общей части и варианта 1 <app:v1>

Команды взяты из журнала «commands-v1.txt» и сгруппированы по
узлам. Каждый листинг выполняется в указанном сетевом пространстве
имён после назначения адресов интерфейсам.

#raw(range(1, 5).map(node => (
    ("# ПК" + str(node),) + entries(1, node)
  ).join("\n")).join("\n\n"), lang: "sh", block: true)

= Маршруты варианта 6 для IPv4 <app:v2-ipv4>

Список включает правила выбора таблиц, хост-маршруты через прямых
соседей в main и маршруты из таблиц 101–104. Команды для каждого
узла взяты из журнала «commands-v6.txt».

#v2-listings(4)

= Маршруты варианта 6 для IPv6 <app:v2-ipv6>

#v2-listings(6)
