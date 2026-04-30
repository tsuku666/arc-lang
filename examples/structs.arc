struct Point {
    x: Float,
    y: Float,
}

fn main() -> Void {
    // Правильно: указываем имена полей через двоеточие
    var p = Point { x: 2.0, y: 3.5 }
    
    // Можно менять порядок полей
    var p2 = Point { y: 5.0, x: 1.5 }
    
    print(p)
}