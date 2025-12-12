# shape_classifier_ros

ROS-нода, которая оборачивает PyTorch-модель классификации геометрических фигур  
(`cube`, `cone`, `cylinder`, `pyramid`, `sphere`, `tor` и т.п.) и публикует
результат по входящим изображениям с камеры.

Подходит, например, для робота-манипулятора, который должен выбирать тип
захвата или траекторию в зависимости от формы объекта.

---

## Возможности

- загрузка **конкретной модели** по параметру `~model_name`;
- инференс на `CPU` или `GPU` (`cuda:0`);
- подписка на `sensor_msgs/Image` (из камеры);
- публикация:
  - метки класса + уверенности (`std_msgs/String`);
  - полного вектора вероятностей (`Float32MultiArray`).

---

## Зависимости

ROS (ROS1, Melodic/Noetic) + Python 3:

- `rospy`
- `sensor_msgs`
- `std_msgs`
- `cv_bridge`
- `opencv-python`
- `torch`
- `torchvision`

Установка PyTorch/torchvision и OpenCV — через `pip` или пакетный менеджер
(в зависимости от твоей системы).

---

## Структура пакета

```text
shape_classifier_ros/
  CMakeLists.txt
  package.xml
  launch/
    classifier.launch
  nodes/
    shape_classifier_node.py
````

Модельки (`.pt`) предполагаются где-то в отдельной папке, например:

```text
/home/you/models/
  shape_classifier_v1.pt
  shape_classifier_v2_ft.pt
```

Каждый `.pt` должен содержать ключи:

* `model_state_dict` — веса модели;
* `class_names` — список строк с именами классов.

---

## Установка

1. Склонировать/скопировать пакет в `catkin_ws/src`:

   ```bash
   cd ~/catkin_ws/src
   git clone <репозиторий> shape_classifier_ros   # или просто скопировать папку
   ```

2. Собрать workspace:

   ```bash
   cd ~/catkin_ws
   catkin_make
   source devel/setup.bash
   ```

3. Убедиться, что зависимости установлены:

   ```bash
   pip install torch torchvision opencv-python
   ```

---

## Launch-файл

`launch/classifier.launch`:

```xml
<launch>
  <node pkg="shape_classifier_ros"
        type="shape_classifier_node.py"
        name="shape_classifier"
        output="screen">

    <!-- где лежат .pt модели -->
    <param name="model_dir"   value="/home/you/models" />

    <!-- имя файла модели без .pt -->
    <param name="model_name"  value="shape_classifier_v2_ft" />

    <!-- устройство: cpu или cuda:0 -->
    <param name="device"      value="cpu" />

    <!-- топик с изображением камеры -->
    <param name="image_topic" value="/camera/color/image_raw" />

    <!-- минимальная уверенность, при которой считаем предсказание надёжным -->
    <param name="conf_threshold" value="0.5" />
  </node>
</launch>
```

---

## Запуск

1. Запустить `roscore` (если ещё не запущен):

   ```bash
   roscore
   ```

2. В другом терминале:

   ```bash
   cd ~/catkin_ws
   source devel/setup.bash

   roslaunch shape_classifier_ros classifier.launch
   ```

3. Если нужно выбрать **другую модель**:

   ```bash
   roslaunch shape_classifier_ros classifier.launch model_name:=shape_classifier_v1
   ```

---

## Параметры

| Параметр          | Тип    | По умолчанию              | Описание                                  |
| ----------------- | ------ | ------------------------- | ----------------------------------------- |
| `~model_dir`      | string | `/home/user/models`       | Каталог с `.pt`-файлами модели            |
| `~model_name`     | string | `shape_classifier_v2_ft`  | Имя файла модели **без** расширения `.pt` |
| `~device`         | string | `cpu`                     | `cpu` или, например, `cuda:0`             |
| `~image_topic`    | string | `/camera/color/image_raw` | Входной топик с изображением камеры       |
| `~conf_threshold` | float  | `0.0`                     | Порог уверенности (используется в логах)  |

---

## Топики

### Подписка

* **`~image_topic`** (`sensor_msgs/Image`)
  Изображение от камеры. Нода конвертирует его через `cv_bridge` и гонит в сеть.

### Публикация

* **`~label`** (`std_msgs/String`)
  Строка вида:

  ```text
  "<имя_класса>:<уверенность>"
  ```

  Например: `"sphere:0.923"`.

* **`~probs`** (`std_msgs/Float32MultiArray`)
  Вектор вероятностей по всем классам в том порядке, в котором они находятся
  в `class_names` внутри `.pt` модели.

---

## Использование с манипулятором

Манипулятор (или планировщик задач):

* подписывается на `shape_classifier/label` и/или `shape_classifier/probs`;
* по предсказанному классу (`cube`, `sphere`, `tor`, …) выбирает:

  * тип захвата,
  * траекторию,
  * место укладки объекта и т.д.

При необходимости можно:

* добавить сервис `classify_once`;
* публиковать индекс класса (`Int32`) вместо строки — это удобно для state-machine.

