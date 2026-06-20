from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Все настройки бота читаются из .env файла.
    Это учебный демо-проект: валюта внутри бота виртуальная,
    реальные деньги нигде не используются и не выводятся.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    BOT_TOKEN: str

    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_USER: str = "ded_case"
    DB_PASSWORD: str = "ded_case_password"
    DB_NAME: str = "ded_case_db"

    ADMIN_IDS: str = ""
    START_BALANCE: int = 1000

    @property
    def admin_ids_list(self) -> list[int]:
        if not self.ADMIN_IDS.strip():
            return []
        return [int(x.strip()) for x in self.ADMIN_IDS.split(",") if x.strip()]

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )


settings = Settings()
