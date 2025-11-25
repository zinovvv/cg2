import pygame
import math

# Настройки
WIDTH, HEIGHT = 800, 600
BACKGROUND_COLOR = (20, 20, 20)
FOV = 600 

# Углы для индикаторов осей
AXIS_ANGLE_Y = 0.8  
AXIS_ANGLE_X = 0.4  

# Угол поворота всей сцены
SCENE_ANGLE_Y = -0.5  

class Point3D:
    """ Класс точки в Пространстве Сцены """
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z

    def rotate_y(self, angle):
        """ Вращение вокруг оси Y"""
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        new_x = self.x * cos_a - self.z * sin_a
        new_z = self.x * sin_a + self.z * cos_a
        return Point3D(new_x, self.y, new_z)

    def rotate_x(self, angle):
        """ Вращение вокруг оси X """
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        new_y = self.y * cos_a - self.z * sin_a
        new_z = self.y * sin_a + self.z * cos_a
        return Point3D(self.x, new_y, new_z)

class Polygon:
    """ 
    Класс многоугольника. 
    """
    def __init__(self, points, color, name):
        self.points = points
        self.color = color
        self.name = name

def project(point):
    """ 
    Преобразование из Пространства Сцены в Пространство Изображения (2D).
    Реализует перспективную проекцию.
    """
    camera_z = point.z + 500 # Сдвиг камеры
    if camera_z <= 0: return None
    scale = FOV / camera_z
    x2d = int(point.x * scale + WIDTH / 2)
    y2d = int(-point.y * scale + HEIGHT / 2 + 100)
    return x2d, y2d

def is_point_in_polygon(x, y, poly_2d_points):
    """
    Растеризация: проверка принадлежности пикселя (x,y) многоугольнику.
    """
    num = len(poly_2d_points)
    j = num - 1
    c = False
    for i in range(num):
        xi, yi = poly_2d_points[i]
        xj, yj = poly_2d_points[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 0.001) + xi):
            c = not c
        j = i
    return c

def draw_axes(surface):
    """ Вспомогательная функция: отрисовка осей координат """
    origin = Point3D(0, 0, 0)
    length = 250
    
    x_axis = Point3D(length, 0, 0)
    y_axis = Point3D(0, length, 0)
    z_axis = Point3D(0, 0, length)
    
    points = [origin, x_axis, y_axis, z_axis]
    rotated = []
    for p in points:
        p_rot = p.rotate_y(AXIS_ANGLE_Y) 
        p_rot = p_rot.rotate_x(AXIS_ANGLE_X) 
        rotated.append(p_rot)
        
    proj = [project(p) for p in rotated]
    if any(p is None for p in proj): return

    p_o, p_x, p_y, p_z = proj
    
    pygame.draw.line(surface, (255, 50, 50), p_o, p_x, 3) 
    pygame.draw.line(surface, (50, 255, 50), p_o, p_y, 3) 
    pygame.draw.line(surface, (50, 100, 255), p_o, p_z, 3) 
    
    font = pygame.font.SysFont('Arial', 20, bold=True)
    surface.blit(font.render("X", 1, (255, 50, 50)), (p_x[0]+10, p_x[1]))
    surface.blit(font.render("Y", 1, (50, 255, 50)), (p_y[0], p_y[1]-25))
    surface.blit(font.render("Z", 1, (50, 100, 255)), (p_z[0]-25, p_z[1]))

# Генерация сцены
all_polygons = [
    # 1. Синяя стена
    Polygon([Point3D(-150, -100, 100), Point3D(-150, 100, 100), 
             Point3D(150, 100, 100), Point3D(150, -100, 100)], 
            (50, 50, 200), "Blue Wall"),

    # 2. Красный треугольник
    Polygon([Point3D(0, 150, 0),         
             Point3D(-80, -150, 250),    
             Point3D(80, -150, 250)],    
            (200, 50, 50), "Red triangle"),
            
    # 3. Желтый треугольник
    Polygon([Point3D(-200, -50, -50), Point3D(-100, -50, -50), Point3D(-150, 50, -50)], 
            (255, 255, 0), "Yellow Front"),

    # 4. Фиолетовая балка
    Polygon([Point3D(-220, 30, 50), Point3D(-220, -30, 50),
             Point3D(220, -30, 180), Point3D(220, 30, 180)],
            (200, 50, 200), "Purple Bar"),

    # 5. Зеленый фон
    Polygon([Point3D(0, -250, 300), Point3D(250, 0, 300),
             Point3D(0, 250, 300), Point3D(-250, 0, 300)],
            (50, 200, 50), "Green BG")
]

# Глобальные переменные для демонстрации (Инспектор)
rendered_z_buffer = []
rendered_id_buffer = [] 

def render_scene(surface_color, surface_depth, visible_polygons_count):
    """
    Основной алгоритм z-буфера.
    Работает в пространстве изображения.
    """
    global rendered_z_buffer, rendered_id_buffer
    
    # Очистка буфера кадра (заполняем фоновым цветом)
    surface_color.fill(BACKGROUND_COLOR)
    surface_depth.fill((0, 0, 0))
    
    draw_axes(surface_color)
    draw_axes(surface_depth)
    
    # Инициализация z-буфера
    # Заполняем "минимальным значением" (бесконечностью)
    z_buffer = [[float('inf') for _ in range(HEIGHT)] for _ in range(WIDTH)]
    # Дополнительный буфер для ID объектов
    id_buffer = [[None for _ in range(HEIGHT)] for _ in range(WIDTH)]
    
    pixels_color = pygame.PixelArray(surface_color)
    pixels_depth = pygame.PixelArray(surface_depth)
    
    # Берем N полигонов для пошаговой демонстрации
    polygons_to_draw = all_polygons[:visible_polygons_count]

    for poly in polygons_to_draw:
        # 1. Вращение полигона (Работа в пространстве сцены)
        rotated_points = [p.rotate_y(SCENE_ANGLE_Y) for p in poly.points]

        # 2. Расчет уравнения несущей плоскости: Ax + By + Cz + D = 0
        # Необходима для интерполяции глубины Z
        p0, p1, p2 = rotated_points[0], rotated_points[1], rotated_points[2]
        
        v1x, v1y, v1z = p1.x - p0.x, p1.y - p0.y, p1.z - p0.z
        v2x, v2y, v2z = p2.x - p0.x, p2.y - p0.y, p2.z - p0.z
        
        A = v1y * v2z - v1z * v2y
        B = v1z * v2x - v1x * v2z
        C = v1x * v2y - v1y * v2x
        D = -(A * p0.x + B * p0.y + C * p0.z)
        
        # 3. Преобразование в растровую форму (Проекция)
        projected = [project(p) for p in rotated_points]
        if any(p is None for p in projected): continue
        
        xs = [p[0] for p in projected]
        ys = [p[1] for p in projected]
        
        # Оптимизация: ограничивающий прямоугольник (Bounding Box)
        min_x, max_x = max(0, min(xs)), min(WIDTH - 1, max(xs))
        min_y, max_y = max(0, min(ys)), min(HEIGHT - 1, max(ys))

        center_y = HEIGHT / 2 + 100

        # Отсечение нелицевых граней
        if abs(C) < 0.001: continue

        # 4. Цикл по пикселям (Сканирование)
        for x in range(min_x, max_x + 1):
            for y in range(min_y, max_y + 1):
                
                # Проверка принадлежности пикселя полигону
                if is_point_in_polygon(x, y, projected):
                    
                    # 5. Вычисление глубины Z(x, y) в центре пикселя
                    # z = -(Ax + By + d)/c
                    world_x = x - WIDTH/2
                    world_y = -(y - center_y) # Коррекция Y

                    current_z = -(A * world_x + B * world_y + D) / C
                    
                    # 6. Сравнение с z-буфером
                    if current_z < z_buffer[x][y]:
                        
                        # Обновление Z-буфера
                        z_buffer[x][y] = current_z
                        id_buffer[x][y] = poly.name
                        
                        # Запись цвета в Буфер Кадра
                        pixels_color[x, y] = poly.color
                        
                        # Визуализация Z-буфера
                        # Нормализация глубины в оттенки серого
                        val = 255 - int((current_z + 100) / 400 * 255)
                        val = max(0, min(255, val))
                        pixels_depth[x, y] = (val, val, val)

    pixels_color.close()
    pixels_depth.close()
    rendered_z_buffer = z_buffer
    rendered_id_buffer = id_buffer

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Lab 2")
    font = pygame.font.SysFont('Consolas', 16)
    
    surface_color = pygame.Surface((WIDTH, HEIGHT))
    surface_depth = pygame.Surface((WIDTH, HEIGHT))
    
    step = 5 
    render_scene(surface_color, surface_depth, step)
    
    mode = 1 
    running = True
    
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            
            if event.type == pygame.KEYDOWN:
                # Переключение режимов отображения
                if event.key == pygame.K_1: mode = 1 # Цвет
                if event.key == pygame.K_2: mode = 2 # Карта глубины
                
                # Пошаговая реализация
                if event.key == pygame.K_SPACE:
                    step += 1
                    if step > len(all_polygons): step = 0
                    render_scene(surface_color, surface_depth, step)

        screen.fill((0,0,0))
        if mode == 1:
            screen.blit(surface_color, (0, 0))
        else:
            screen.blit(surface_depth, (0, 0))

        # Демонстрация текущих параметров
        # Вывод координат и значения Z-буфера под курсором
        mx, my = pygame.mouse.get_pos()
        if 0 <= mx < WIDTH and 0 <= my < HEIGHT:
            z_val = rendered_z_buffer[mx][my]
            obj_name = rendered_id_buffer[mx][my]
            
            info_text = [
                f"Pos: ({mx}, {my})",
                f"Z: {z_val:.1f}" if z_val != float('inf') else "Z: inf",
                f"Obj: {obj_name}" if obj_name else "Obj: None"
            ]
            
            pygame.draw.rect(screen, (0,0,0), (10, 10, 250, 60))
            pygame.draw.rect(screen, (255,255,255), (10, 10, 250, 60), 1)
            
            for i, l in enumerate(info_text):
                screen.blit(font.render(l, True, (255, 255, 255)), (20, 15 + i*18))
            
            pygame.draw.circle(screen, (255,255,255), (mx, my), 5, 1)

        hint = font.render(f"Mode: [1]Color [2]Depth | [SPACE] Step-by-Step ({step}/5)", True, (150, 150, 150))
        screen.blit(hint, (10, HEIGHT - 30))
        
        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()