# Умный анализатор финансов

Учебный мини-проект по дисциплине «Технологии создания и поддержки ПО». Актуальная и единственная рабочая версия находится в каталоге [`FinanceAnalyzer`](FinanceAnalyzer/).

## Быстрые ссылки

- [Запуск, реализованные сценарии и демонстрация](FinanceAnalyzer/README.md)
- [Техническое задание](FinanceAnalyzer/docs/ТЗ_новое.docx)
- [UML-диаграммы](FinanceAnalyzer/docs/UML_diagrammy_nedelya_2.docx)
- [Декомпозиция задач](FinanceAnalyzer/docs/Декомпозиция.docx)
- [Исходное состояние проекта на начало семестра](FinanceAnalyzer/docs/Исходное_состояние_проекта.docx)
- [Техническая документация](FinanceAnalyzer/docs/architecture.md)
- [Тест-план и инструкция запуска тестов](FinanceAnalyzer/docs/testing.md)
- [Результаты тестирования](FinanceAnalyzer/docs/test-results.md)
- [Установка и запуск](FinanceAnalyzer/docs/installation.md)
- [Руководство пользователя](FinanceAnalyzer/docs/user-guide.md)
- [Известные ограничения](FinanceAnalyzer/docs/limitations.md)

## Запуск приложения

Запустите Docker Desktop, откройте PowerShell в каталоге `FinanceAnalyzer` и выполните:

```powershell
docker compose up --build
```

После запуска откройте [http://localhost:8000](http://localhost:8000).

## Структура репозитория

```text
FinanceAnalyzer/
├── app/                  исходный код и HTML-шаблоны
├── tests/                модульные и интеграционные тесты
├── docs/                 ТЗ, UML, декомпозиция и документация
├── compose.yaml          запуск приложения и PostgreSQL
├── requirements.txt      зависимости приложения
├── requirements-test.txt зависимости тестов
└── README.md             сценарий запуска и защиты
```

Старый дублирующий вариант приложения удалён, чтобы при проверке использовалась только актуальная версия. Финальный этап включает таблицу фактических результатов тестирования, сведения об исправленных дефектах, инструкции установки и использования, а также автоматический запуск тестов в GitHub Actions.
