fn main() -> Void {
  var total = 0
  var n = 0

  while n < 10 {
    n = n + 1

    if n == 5 {
      continue
    }
    if n == 9 {
      break
    }
    total = total + n
  }

  assert(total == 31)
  print(total)
}
// В этом примере мы используем цикл while для суммирования чисел от 1 до 10, пропуская число 5 и останавливаясь перед числом 9. В итоге мы получаем сумму 31 (1 + 2 + 3 + 4 + 6 + 7 + 8).