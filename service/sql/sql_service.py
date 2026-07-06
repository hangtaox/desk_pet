import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, Boolean, DateTime, Date, ForeignKey, JSON, UniqueConstraint, event
from sqlalchemy.orm import declarative_base, relationship
from utils.logger import logger
# 获取当前文件所在目录，数据库文件会生成在这里
current_dir = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(current_dir, 'init_app.db')

# 创建数据库引擎
# check_same_thread=False: 允许 Flask 多线程访问 SQLite
# timeout=30: 写入锁等待 30 秒而不是立即报错
engine = create_engine(
    f'sqlite:///{db_path}',
    echo=False,
    connect_args={'check_same_thread': False, 'timeout': 30}
)

# 启用 WAL 模式：允许并发读取 + 一个写入，避免 "database is locked"
@event.listens_for(engine, "connect")
def _set_sqlite_wal(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()

base = declarative_base()

class Users(base):
    __tablename__="Users"
    id = Column(Integer,primary_key=True,autoincrement=True)
    users_name = Column(String(50),unique=True,nullable=False)
    password = Column(String(256),unique=False,nullable=False)
    email = Column(String(50),unique=True,nullable=True)
    create_time = Column(DateTime,default=datetime.now)

class Activitylog(base):
    __tablename__ = "Activitylog"
    user_id = Column(Integer,ForeignKey('Users.id'))
    id = Column(Integer,primary_key=True,autoincrement=True)
    time = Column(DateTime)
    event = Column(JSON)

class Diary(base):
    """
    日记表
    唯一约束：每个用户每天每个角色只能有一条日记
    """
    __tablename__ = "Diary"
    
    # 联合唯一约束：user_id + character_key + diary_date
    __table_args__ = (
        UniqueConstraint('user_id', 'character_key', 'diary_date', 
                        name='uix_user_character_date'),
    )
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('Users.id'), nullable=False)
    character_key = Column(String, nullable=False)
    
    # 日记日期（用于唯一约束，不含时间）
    diary_date = Column(Date, nullable=False)
    
    # 创建时间（含时间，用于显示）
    create_time = Column(DateTime, default=datetime.now)
    
    content = Column(Text, nullable=False)

class Character(base):
    __tablename__ = "Character"
    id = Column(Integer,primary_key=True,autoincrement=True)
    char_key = Column(String(50))
    name = Column(String(50))

    system_prompt = Column(Text,nullable=True)
    
class FewShot(base):
    __tablename__ = "few_shot"

    id = Column(Integer,primary_key=True,autoincrement=True)
    character_id = Column(Integer,ForeignKey('Character.id'))

    role = Column(String(20),nullable=False)
    content = Column(Text,nullable=False)

class Knowledge(base):
    __tablename__ = "knowledge"
    id = Column(Integer,primary_key=True,autoincrement=True)
    character_id = Column(Integer,ForeignKey('Character.id'))
    
    keyword = Column(JSON)
    scenario = Column(Text)        # 用户提问场景 (User 说的部分)
    response_content = Column(Text) # 角色设定的回答 (Assistant 说的部分)
    text_to_embed = Column(Text)    # 组合好的长文本（如果你以后想接类似 Milvus/FAISS 的向量数据库，留着这个很有用）


class ChatSession(base):
    """
    聊天会话表 - 类似 DeepSeek 左侧的会话列表
    每个会话对应一个角色，包含多条消息
    """
    __tablename__ = "ChatSession"
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 关联用户（谁创建的会话）
    user_id = Column(Integer, ForeignKey('Users.id'), nullable=False)
    
    # 关联角色（和哪个角色聊天）
    character_id = Column(Integer, ForeignKey('Character.id'), nullable=False)
    
    # 会话标题（可自动生成，如"关于宵宫的对话"或取第一条消息前10字）
    title = Column(String(100), nullable=True)
    
    # 会话创建和更新时间
    create_time = Column(DateTime, default=datetime.now)
    update_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    # 软删除标记（不真正删除，只是隐藏）
    is_deleted = Column(Boolean, default=False)
    
    # 关系：一个会话有多条消息
    messages = relationship("Message", back_populates="session", 
                           order_by="Message.create_time",
                           cascade="all, delete-orphan")
    
    # 关系：关联的角色
    character = relationship("Character")
    
    def __repr__(self):
        return f"<ChatSession(id={self.id}, title='{self.title}', character='{self.character.name if self.character else None}')>"


class Message(base):
    """
    消息表 - 存储每个会话内的聊天内容
    """
    __tablename__ = "Message"
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 关联会话
    session_id = Column(Integer, ForeignKey('ChatSession.id'), nullable=False)
    
    # 消息角色：user(用户) / assistant(AI) / system(系统提示)
    role = Column(String(20), nullable=False)
    
    # 消息内容
    content = Column(Text, nullable=False)
    
    # 消息类型：text(文本) / voice(语音) / image(图片)
    msg_type = Column(String(20), default="text")
    
    # 创建时间
    create_time = Column(DateTime, default=datetime.now)
    
    # 语音消息的文件路径（如果是语音类型）
    audio_path = Column(String(255), nullable=True)
    
    # 关联会话对象
    session = relationship("ChatSession", back_populates="messages")
    
    def __repr__(self):
        return f"<Message(id={self.id}, role='{self.role}', content='{self.content[:30]}...')>"


def init_characters_data():
    """从配置文件初始化角色数据到数据库"""
    import sys
    import os
    
    # 添加项目根目录到路径，以便导入 character_loader
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, project_root)
    
    from service.config_loader.character_loader import ConfigLoader
    
    loader = ConfigLoader()
    characters_data = loader.get_all_characters_data()
    
    from sqlalchemy.orm import sessionmaker
    Session = sessionmaker(bind=engine)
    db = Session()
    
    try:
        for char_data in characters_data:
            char_key = char_data['char_key']
            
            # 检查角色是否已存在
            existing = db.query(Character).filter_by(char_key=char_key).first()
            if existing:
                logger.info(f"角色 '{char_key}' 已存在，跳过...")
                continue
            
            # 创建角色
            char = Character(
                char_key=char_key,
                name=char_data['name'],
                system_prompt=char_data['system_prompt']
            )
            db.add(char)
            db.flush()  # 获取char.id
            
            # 添加few-shot示例
            for i, shot in enumerate(char_data['few_shots']):
                few_shot = FewShot(
                    character_id=char.id,
                    role=shot['role'],
                    content=shot['content']
                )
                db.add(few_shot)
            
            logger.info(f"已导入角色: {char_key} ({char_data['name']}) - {len(char_data['few_shots'])} 条示例")

        db.commit()
        logger.info("角色数据初始化完成！")

    except Exception as e:
        db.rollback()
        logger.error(f"初始化角色数据失败: {e}", exc_info=True)
        raise
    finally:
        db.close()


def init_db():
    """初始化数据库表结构 + 角色数据（幂等，已存在的表和角色会跳过）"""
    logger.info(f"[DB] 数据库路径: {db_path}")
    base.metadata.create_all(engine)
    logger.info("[DB] 表结构检查完成")
    init_characters_data()


if __name__ == "__main__":
    init_db()
