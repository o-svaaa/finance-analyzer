# Установка, настройка и запуск

## Требования

- Windows 10/11, Linux или macOS;
- Docker Desktop либо Docker Engine с Compose;
- свободный локальный порт `8000`;
- доступ к интернету при первом запуске для загрузки образов Python и PostgreSQL.

## Запуск через Docker Desktop на Windows

1. Скачайте актуальный архив репозитория и распакуйте его.
2. Откройте каталог `FinanceAnalyzer`, в котором находятся `compose.yaml` и `Dockerfile`.
3. Запустите Docker Desktop и дождитесь запуска Docker Engine.
4. Откройте PowerShell в каталоге `FinanceAnalyzer`.
5. Выполните:

```powershell
docker compose up --build
```

После появления сообщения `Uvicorn running on http://0.0.0.0:8000` откройте [http://localhost:8000](http://localhost:8000).

PostgreSQL хранит данные в томе `finance_data`, поэтому обычная остановка и повторный запуск не удаляют аккаунты и операции.

## Остановка и повторный запуск

Для остановки процесса, запущенного в текущем PowerShell, нажмите `Ctrl+C`. Контейнеры можно остановить командой:

```powershell
docker compose down
```

Повторный запуск без пересборки:

```powershell
docker compose up
```

Команда ниже удаляет контейнеры вместе с томом PostgreSQL и всеми сохранёнными данными. Она используется только для намеренного полного сброса демонстрационной базы:

```powershell
docker compose down -v
```

## Настройка без Docker

Для запуска необходим PostgreSQL и переменная `DATABASE_URL`. Пользователь базы должен иметь право создавать таблицы.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DATABASE_URL = "postgresql://finance:YOUR_PASSWORD@localhost:5432/finance"
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

## Проверка установки

1. Откройте `http://localhost:8000`.
2. Зарегистрируйте тестовый аккаунт.
3. Добавьте расход и убедитесь, что он появился в журнале операций.
4. Выполните [автоматические тесты](testing.md).

## Типовые проблемы

| Сообщение | Причина | Решение |
| --- | --- | --- |
| `docker is not recognized` | Docker Desktop не установлен либо команда отсутствует в `PATH` | Установить или перезапустить Docker Desktop и открыть новый PowerShell |
| `cannot connect to docker_engine` | Docker Engine ещё не запущен | Запустить Docker Desktop и дождаться состояния Running |
| `TLS handshake timeout` при `docker pull` | Docker не может подключиться к Docker Hub | Проверить интернет, системный VPN или другую сеть; перезапустить Docker Desktop и повторить загрузку |
| Порт `8000` занят | Другое приложение использует порт | Остановить другое приложение либо изменить левую часть `127.0.0.1:8000:8000` в `compose.yaml` |
