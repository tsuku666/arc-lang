fn fib(n: Int) -> Int {
  if n <= 1 {
    return n
  }
  return fib(n - 1) + fib(n - 2)
}

fn main() -> Void {
  var values: List[Int] = []
  for n in range(8) {
    push(values, fib(n))
  }
  print(values[3])
}
