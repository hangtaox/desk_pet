import time
from openai import OpenAI
from sqlalchemy.orm import sessionmaker

from service.sql.sql_service import engine, Activitylog, Diary, Character, FewShot
from utils.config_loader import get_deepseek_config
from utils.logger import logger

SessionLocal = sessionmaker(bind=engine)


class LLMService:
    def __init__(self):
        cfg = get_deepseek_config()
        self.client = OpenAI(
            base_url=cfg['base_url'],
            api_key=cfg['api_key'],
        )
        self.model = cfg['model']

    def get_response(self, messages):
        start = time.time()
        try:
            logger.info(f"[LLM] 调用开始, model={self.model}, messages={len(messages)} 条")
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=False
            )
            elapsed = time.time() - start
            if response.choices and len(response.choices) > 0:
                content = response.choices[0].message.content
                tokens = response.usage.total_tokens if response.usage else 0
                logger.info(
                    f"[LLM] 调用成功, 耗时={elapsed:.1f}s, tokens={tokens}, "
                    f"回复长度={len(content) if content else 0} 字"
                )
                return content
            else:
                raise ValueError(f"LLM返回空choices，完整响应: {response}")
        except Exception as e:
            elapsed = time.time() - start
            logger.error(
                f"[LLM] 调用失败, 耗时={elapsed:.1f}s, {type(e).__name__}: {e}",
                exc_info=True
            )
            raise

class PersonaService:
    def __init__(self):
        self.db = SessionLocal()

    def get_system_prompt(self, character_key):
        char = self.db.query(Character).filter_by(char_key=character_key).first()
        return char.system_prompt if char else ""

    def get_few_shot(self, character_key):
        """从数据库获取角色的few-shot示例对话"""
        char = self.db.query(Character).filter_by(char_key=character_key).first()
        if not char: return []
        
        # 直接查询FewShot表，根据character_id过滤
        shots = self.db.query(FewShot).filter_by(character_id=char.id).order_by(FewShot.id).all()
        return [{"role": s.role, "content": s.content} for s in shots]
    
    def __del__(self):
        # 销毁时关闭连接
        self.db.close()  