import os
import time
import uuid
from flask import Flask, request, jsonify
from sqlalchemy.orm import Session, sessionmaker
from service.sql.sql_service import Character, engine, Activitylog, Users, Diary, ChatSession, Message
from datetime import datetime, date
from sqlalchemy import func

from service.llm.llm_service import LLMService, PersonaService
from service.auth.jwt_service import require_auth
from utils.logger import logger
from schemas.chat import SendMessageRequest, CreateSessionRequest
from schemas.diary import GenerateDiaryRequest, DiaryByDateQuery
from utils.validate import validate_body, validate_query
from utils.exceptions import (
    AppException, NotFoundError, ValidationError, LLMServiceError, UnauthorizedError
)
from utils.error_codes import ErrorCode
from schemas.auth import LoginRequest, RegisterRequest

app = Flask(__name__)

SessionLocal = sessionmaker(bind=engine)


# ==================== 请求日志中间件 ====================

@app.before_request
def before_request():
    """记录请求开始时间和 request_id"""
    request.start_time = time.time()
    request.request_id = str(uuid.uuid4())[:8]


@app.after_request
def after_request(response):
    """记录请求耗时、状态码"""
    elapsed = time.time() - getattr(request, 'start_time', time.time())
    rid = getattr(request, 'request_id', '--------')
    logger.info(
        f"[{rid}] {request.method} {request.path} → {response.status_code} ({elapsed:.3f}s)"
    )
    return response


# ==================== 全局错误处理器 ====================

@app.errorhandler(AppException)
def handle_app_exception(e: AppException):
    """处理业务异常 → 返回结构化 JSON"""
    logger.warning(f"业务异常: {e}")
    return jsonify({"code": e.code, "msg": e.msg}), e.http_status


@app.errorhandler(404)
def handle_not_found(e):
    """处理 Flask 404（路由不存在）→ 返回 JSON 而非 HTML"""
    return jsonify({"code": ErrorCode.NOT_FOUND, "msg": "接口不存在"}), 404


@app.errorhandler(405)
def handle_method_not_allowed(e):
    """处理 Flask 405（请求方法不允许）→ 返回 JSON 而非 HTML"""
    return jsonify({"code": 40500, "msg": "请求方法不允许"}), 405


@app.errorhandler(500)
def handle_internal_error(e):
    """
    兜底：未预期的异常
    完整堆栈只写入日志文件，客户端只收到安全提示
    """
    logger.error(f"未捕获异常: {e}", exc_info=True)
    return jsonify({"code": ErrorCode.INTERNAL_ERROR, "msg": "服务器内部错误，请联系管理员"}), 500


# ==================== API 路由 ====================

# ── 认证 API ──

@app.route('/api/login', methods=['POST'])
@validate_body(LoginRequest)
def api_login():
    """
    用户登录（HTTP API）

    请求体：{"username": "...", "password": "...", "remember_me": false}

    成功响应：{"code": 200, "msg": "登录成功", "data": {"user": {...}, "access_token": "..."}}
    失败响应：{"code": 40100, "msg": "用户名或密码错误"}
    """
    from werkzeug.security import check_password_hash
    from service.auth.jwt_service import generate_token

    data = request.validated_data
    db_session = SessionLocal()

    try:
        user = db_session.query(Users).filter_by(users_name=data.username).first()

        if not user:
            raise UnauthorizedError(msg="用户名或密码错误")

        if not check_password_hash(user.password, data.password):
            raise UnauthorizedError(msg="用户名或密码错误")

        token_data = generate_token(user.id, remember_me=data.remember_me)

        logger.info(f"[登录] 用户 {user.users_name} (id={user.id}) 登录成功")

        return jsonify({
            "code": 200,
            "msg": "登录成功",
            "data": {
                "user": {
                    "id": user.id,
                    "username": user.users_name,
                    "email": user.email
                },
                "access_token": token_data["access_token"],
                "expires_in": token_data["expires_in"]
            }
        })

    except AppException:
        raise
    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


@app.route('/api/register', methods=['POST'])
@validate_body(RegisterRequest)
def api_register():
    """
    用户注册（HTTP API）

    请求体：{"username": "...", "password": "...", "email": "..."}

    成功响应：{"code": 200, "msg": "注册成功", "data": {"user": {...}}}
    失败响应：{"code": 42200, "msg": "用户名已存在"}
    """
    from werkzeug.security import generate_password_hash

    data = request.validated_data
    db_session = SessionLocal()

    try:
        existing = db_session.query(Users).filter_by(users_name=data.username).first()
        if existing:
            raise ValidationError(msg=f"用户名 '{data.username}' 已被注册")

        new_user = Users(
            users_name=data.username,
            password=generate_password_hash(data.password),
            email=data.email,
            create_time=datetime.now()
        )
        db_session.add(new_user)
        db_session.commit()

        logger.info(f"[注册] 新用户 {data.username} (id={new_user.id}) 注册成功")

        return jsonify({
            "code": 200,
            "msg": "注册成功",
            "data": {
                "user": {
                    "id": new_user.id,
                    "username": new_user.users_name,
                    "email": new_user.email
                }
            }
        })

    except AppException:
        db_session.rollback()
        raise
    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


# ── 活动记录 API ──

@app.route('/api/record_activity',methods=['POST'])
@require_auth
def record_activity():
    db_session = SessionLocal()

    try:
        data = request.json
        if not data:
            raise ValidationError(msg="没有收到数据")

        start_time = data.get('start_time')
        user_id = request.current_user_id
        event_time = datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")
        new_log = Activitylog(
            user_id=user_id,
            time = event_time,
            event = data
        )
        db_session.add(new_log)
        db_session.commit()

        return jsonify({"status": "success", "message": "活动记录已安全落袋！"})

    except Exception:
        db_session.rollback()
        raise

    finally:
        db_session.close()


@app.route('/api/generate_diary', methods=['POST'])
@require_auth
@validate_body(GenerateDiaryRequest)
def generate_diary():
    """
    生成/重新生成指定日期的日记（同步接口）
    请求体：{
        "character_key": "yoimiya",
        "diary_date": "2026-06-03"    // 可选，默认今天
    }

    响应：{
        "status": "success",
        "message": "日记生成成功",
        "diary": {
            "id": 1,
            "content": "日记内容...",
            "create_time": "2025-05-25T10:30:00"
        }
    }
    """
    db_session = SessionLocal()
    try:
        # 获取请求数据
        data = request.validated_data

        character_key = data.character_key
        user_id = request.current_user_id

        # 解析目标日期
        diary_date_str = data.diary_date
        if diary_date_str:
            target_date = datetime.strptime(diary_date_str, "%Y-%m-%d").date()
        else:
            target_date = date.today()

        target_start = datetime.combine(target_date, datetime.min.time())
        target_end = datetime.combine(target_date, datetime.max.time())

        logger.info(f"[日记生成] 目标日期: {target_date}")
        
        # 查询该用户今天的活动记录
        query = db_session.query(Activitylog).filter(
            Activitylog.time >= target_start,
            Activitylog.time <= target_end
        )
        
        if user_id:
            query = query.filter(Activitylog.user_id == user_id)
        
        logs = query.all()
        
        if not logs:
            return jsonify({
                "status": "no_data",
                "message": f"{target_date} 没有活动记录"
            })
        
        logger.info(f"[日记生成] 找到 {len(logs)} 条活动记录")
        
        # 汇总活动数据
        summary = {}
        for log in logs:
            activity_name = log.event.get("activity")
            activate_time = log.event.get("active_time", 0)
            start_time = log.event.get("start_time", "未知时间")
            
            if activity_name not in summary:
                summary[activity_name] = {
                    "total_time": activate_time,
                    "time_slots": [start_time],
                    "count": 1
                }
            else:
                summary[activity_name]["total_time"] += activate_time
                summary[activity_name]["time_slots"].append(start_time)
                summary[activity_name]["count"] += 1
        
        # 构建活动描述文本
        activity_text = f"今天是 {target_date.strftime('%Y年%m月%d日')}，用户的活动记录如下：\n\n"
        
        for name, data in summary.items():
            total = data.get("total_time", 0)
            count = data.get("count", 1)
            time_list = data.get("time_slots", [])
            
            formatted_times = ", ".join(time_list[:5])
            if len(time_list) > 5:
                formatted_times += f" 等共{len(time_list)}次"
            
            minutes = total // 60
            seconds = total % 60
            if minutes > 0:
                time_str = f"{minutes}分{seconds}秒"
            else:
                time_str = f"{seconds}秒"
            activity_text += f"• [{formatted_times}] 使用了 {name}，累计使用 {count} 次，总时长 {time_str}\n"
        
        # 获取角色设定
        character = db_session.query(Character).filter(Character.char_key == character_key).first()
        if not character:
            raise NotFoundError(ErrorCode.CHARACTER_NOT_FOUND, f"找不到角色: {character_key}")
        
        character_prompt = character.system_prompt or f"你是{character.name}，请以{character.name}的口吻写日记。"
        
        # 调用LLM生成日记内容
        logger.info(f"[日记生成] 开始调用LLM生成日记...")
        
        diary_prompt = f"""{character_prompt}

今天你需要根据用户的活动记录写一篇日记。
日记要求：
1. 以第一人称"我"来写
2. 语气要符合你的角色性格
3. 内容要基于用户的真实活动记录
4. 可以加入一些对用户的关心、吐槽或鼓励
5. 日记长度控制在200-400字

用户的活动记录：
{activity_text}

请写一篇今天的日记："""

        llm_service = LLMService()
        messages = [{"role": "user", "content": diary_prompt}]
        diary_content = llm_service.get_response(messages)
        
        if not diary_content:
            raise LLMServiceError(msg="生成日记失败，LLM 返回空内容")
        
        # 保存到数据库（更新或插入）
        existing_diary = db_session.query(Diary).filter(
            Diary.user_id == user_id,
            Diary.character_key == character_key,
            Diary.diary_date == target_date
        ).first()
        
        if existing_diary:
            existing_diary.content = diary_content
            existing_diary.create_time = datetime.now()
            db_session.commit()
            logger.info(f"[日记生成] 更新已有日记，ID: {existing_diary.id}")
            saved_diary = existing_diary
        else:
            new_diary = Diary(
                user_id=user_id,
                character_key=character_key,
                diary_date=target_date,
                create_time=datetime.now(),
                content=diary_content
            )
            db_session.add(new_diary)
            db_session.commit()
            logger.info(f"[日记生成] 插入新日记，ID: {new_diary.id}")
            saved_diary = new_diary
        
        return jsonify({
            "status": "success",
            "message": "日记生成成功",
            "diary": {
                "id": saved_diary.id,
                "content": saved_diary.content,
                "diary_date": saved_diary.diary_date.isoformat() if saved_diary.diary_date else None,
                "create_time": saved_diary.create_time.isoformat() if saved_diary.create_time else None,
                "character_key": saved_diary.character_key,
                "user_id": saved_diary.user_id
            }
        })
        
    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


@app.route('/api/diary/by_date', methods=['GET'])
@require_auth
@validate_query(DiaryByDateQuery)
def get_diary_by_date():
    """
    按日期查询日记（不传 diary_date 则默认查今天）

    请求参数:
        - character_key: 角色标识 (query param, 必填)
        - diary_date: 日期字符串 YYYY-MM-DD (query param, 可选，默认今天)

    响应 (查到日记时):
        {
            "status": "success",
            "diary": {
                "id": 1, "content": "...", "diary_date": "2026-06-03",
                "create_time": "2026-06-03T10:30:00",
                "character_key": "yoimiya", "user_id": 1
            },
            "stale_info": {                    // 仅当天日记返回此字段
                "last_activity_time": "...",   // 当天最后活动时间
                "diary_create_time": "...",    // 日记生成时间
                "gap_hours": 8.5,             // 时间差（小时）
                "is_stale": true              // gap > 1 小时
            }
        }
    """
    db_session = SessionLocal()
    try:
        data = request.validated_data
        character_key = data.character_key
        user_id = request.current_user_id
        diary_date_str = data.diary_date

        # 解析日期，默认今天
        if diary_date_str:
            target_date = datetime.strptime(diary_date_str, "%Y-%m-%d").date()
        else:
            target_date = date.today()

        logger.info(f"[查询日记] 用户: {user_id}, 角色: {character_key}, 日期: {target_date}")

        query = db_session.query(Diary).filter(
            Diary.character_key == character_key,
            Diary.diary_date == target_date
        )

        if user_id:
            query = query.filter(Diary.user_id == user_id)

        diary = query.order_by(Diary.create_time.desc()).first()

        if diary:
            result = {
                "status": "success",
                "diary": {
                    "id": diary.id,
                    "content": diary.content,
                    "diary_date": diary.diary_date.isoformat() if diary.diary_date else None,
                    "create_time": diary.create_time.isoformat() if diary.create_time else None,
                    "character_key": diary.character_key,
                    "user_id": diary.user_id
                }
            }

            # ── 仅当天日记返回 stale_info ──
            if target_date == date.today():
                stale_info = _compute_stale_info(db_session, diary, user_id, target_date)
                if stale_info:
                    result["stale_info"] = stale_info

            return jsonify(result)
        else:
            return jsonify({
                "status": "not_found",
                "message": f"{target_date} 还没有日记"
            })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


def _compute_stale_info(db_session, diary, user_id, target_date):
    """
    计算日记过期信息：比较日记生成时间 vs 当天最后活动时间

    Returns:
        dict or None: {"last_activity_time", "diary_create_time", "gap_hours", "is_stale"}
    """
    try:
        day_start = datetime.combine(target_date, datetime.min.time())
        day_end = datetime.combine(target_date, datetime.max.time())

        # 查当天最后一条活动时间
        last_activity = db_session.query(func.max(Activitylog.time)).filter(
            Activitylog.time >= day_start,
            Activitylog.time <= day_end
        )
        if user_id:
            last_activity = last_activity.filter(Activitylog.user_id == user_id)

        last_activity_time = last_activity.scalar()

        if not last_activity_time:
            return None

        diary_time = diary.create_time
        if not diary_time:
            return None

        gap = last_activity_time - diary_time
        gap_hours = gap.total_seconds() / 3600.0

        return {
            "last_activity_time": last_activity_time.isoformat(),
            "diary_create_time": diary_time.isoformat(),
            "gap_hours": round(gap_hours, 1),
            "is_stale": gap_hours > 1.0
        }
    except Exception as e:
        logger.error(f"[stale_info] 计算失败: {e}")
        return None


@app.route('/api/diary/dates', methods=['GET'])
@require_auth
@validate_query(DiaryByDateQuery)
def list_diary_dates():
    """
    列出用户所有有日记的日期（按日期倒序）

    请求参数:
        - character_key: 角色标识 (query param, 必填)

    响应:
        {
            "status": "success",
            "dates": ["2026-06-03", "2026-06-02", "2026-06-01"]
        }
    """
    db_session = SessionLocal()
    try:
        data = request.validated_data
        character_key = data.character_key
        user_id = request.current_user_id

        query = db_session.query(Diary.diary_date).filter(
            Diary.character_key == character_key
        )
        if user_id:
            query = query.filter(Diary.user_id == user_id)

        dates = query.distinct().order_by(Diary.diary_date.desc()).all()
        date_list = [d[0].isoformat() if isinstance(d[0], date) else str(d[0]) for d in dates]

        return jsonify({
            "status": "success",
            "dates": date_list
        })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


# 保留旧接口兼容性，重定向到新接口
@app.route('/api/diary/today', methods=['GET'])
@require_auth
def get_today_diary():
    """兼容旧接口：直接委托给 by_date"""
    return get_diary_by_date()


# ==================== 聊天 API ====================

@app.route('/api/chat/send', methods=['POST'])
@require_auth
@validate_body(SendMessageRequest)
def chat_send():
    """
    发送消息并获取 AI 回复（同步接口）
    服务器端完成：保存用户消息 → 获取角色设定 → 调用LLM → 保存AI回复 → 返回结果

    请求体：
    {
        "character_key": "yoimiya",
        "content": "你好",
        "msg_type": "text",       // 可选，默认 "text"
        "session_id": null        // 可选，null 则自动创建新会话
    }

    响应：
    {
        "status": "success",
        "session_id": 1,
        "user_message": {"id": 1, "content": "...", ...},
        "ai_message": {"id": 2, "content": "...", ...}
    }
    """
    db_session = SessionLocal()
    try:
        data = request.validated_data

        user_id = request.current_user_id
        character_key = data.character_key
        content = data.content
        msg_type = data.msg_type

        # 1. 获取或创建会话
        session_id = data.session_id
        if session_id:
            chat_session = db_session.query(ChatSession).filter_by(
                id=session_id, user_id=user_id, is_deleted=False
            ).first()
            if not chat_session:
                raise NotFoundError(ErrorCode.SESSION_NOT_FOUND, f"会话不存在: {session_id}")
        else:
            # 自动创建新会话
            char = db_session.query(Character).filter_by(char_key=character_key).first()
            char_name = char.name if char else "AI助手"
            chat_session = ChatSession(
                user_id=user_id,
                character_id=char.id if char else 1,
                title=f"与{char_name}的对话"
            )
            db_session.add(chat_session)
            db_session.flush()  # 获取 chat_session.id

        # 2. 保存用户消息
        user_msg = Message(
            session_id=chat_session.id,
            role="user",
            content=content,
            msg_type=msg_type
        )
        db_session.add(user_msg)
        db_session.flush()  # 获取 user_msg.id

        # 3. 更新会话时间
        chat_session.update_time = datetime.now()

        # 4. 获取角色设定 + few-shot 示例
        persona_service = PersonaService()
        system_prompt = persona_service.get_system_prompt(character_key)
        few_shots = persona_service.get_few_shot(character_key)

        # 5. 构建消息列表并调用 LLM
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(few_shots)
        messages.append({"role": "user", "content": content})

        llm_service = LLMService()
        ai_response = llm_service.get_response(messages)

        if not ai_response:
            db_session.rollback()
            raise LLMServiceError(msg="LLM 返回空响应")

        # 6. 保存 AI 回复
        ai_msg = Message(
            session_id=chat_session.id,
            role="assistant",
            content=ai_response,
            msg_type="text"
        )
        db_session.add(ai_msg)

        db_session.commit()

        # 7. 构建返回结果
        def msg_to_dict(msg):
            return {
                "id": msg.id,
                "content": msg.content,
                "role": msg.role,
                "msg_type": msg.msg_type,
                "create_time": msg.create_time.isoformat() if msg.create_time else None,
                "audio_path": msg.audio_path
            }

        return jsonify({
            "status": "success",
            "session_id": chat_session.id,
            "user_message": msg_to_dict(user_msg),
            "ai_message": msg_to_dict(ai_msg)
        })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


@app.route('/api/chat/sessions', methods=['GET'])
@require_auth
def list_chat_sessions():
    """
    获取用户的所有会话列表（按更新时间倒序）

    响应:
    {
        "status": "success",
        "sessions": [
            {
                "id": 1,
                "title": "与宵宫的对话",
                "character_name": "长野原宵宫",
                "character_key": "yoimiya",
                "update_time": "...",
                "create_time": "..."
            }
        ]
    }
    """
    db_session = SessionLocal()
    try:
        user_id = request.current_user_id

        sessions = db_session.query(ChatSession).filter_by(
            user_id=user_id,
            is_deleted=False
        ).order_by(ChatSession.update_time.desc()).all()

        result = []
        for s in sessions:
            char = db_session.query(Character).filter_by(id=s.character_id).first()
            result.append({
                "id": s.id,
                "title": s.title,
                "character_name": char.name if char else "AI助手",
                "character_key": char.char_key if char else "",
                "update_time": s.update_time.isoformat() if s.update_time else None,
                "create_time": s.create_time.isoformat() if s.create_time else None
            })

        return jsonify({
            "status": "success",
            "sessions": result
        })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


@app.route('/api/chat/sessions', methods=['POST'])
@require_auth
@validate_body(CreateSessionRequest)
def create_chat_session():
    """
    创建新会话

    请求体：
    {
        "character_key": "yoimiya",
        "title": "与宵宫的对话"   // 可选
    }
    """
    db_session = SessionLocal()
    try:
        data = request.validated_data

        user_id = request.current_user_id
        character_key = data.character_key

        char = db_session.query(Character).filter_by(char_key=character_key).first()
        if not char:
            raise NotFoundError(ErrorCode.CHARACTER_NOT_FOUND, f"找不到角色: {character_key}")

        title = data.title or f"与{char.name}的对话"

        session = ChatSession(
            user_id=user_id,
            character_id=char.id,
            title=title
        )
        db_session.add(session)
        db_session.commit()

        return jsonify({
            "status": "success",
            "session": {
                "id": session.id,
                "title": session.title,
                "character_name": char.name,
                "character_key": char.char_key,
                "create_time": session.create_time.isoformat() if session.create_time else None
            }
        })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


@app.route('/api/chat/sessions/<int:session_id>', methods=['DELETE'])
@require_auth
def delete_chat_session(session_id):
    """
    软删除会话（将 is_deleted 标记为 True）

    响应:
        {"status": "success", "message": "会话已删除"}
    """
    db_session = SessionLocal()
    try:
        session = db_session.query(ChatSession).filter_by(id=session_id).first()
        if not session:
            raise NotFoundError(ErrorCode.SESSION_NOT_FOUND, f"会话不存在: {session_id}")

        session.is_deleted = True
        db_session.commit()

        return jsonify({
            "status": "success",
            "message": "会话已删除"
        })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


@app.route('/api/chat/sessions/<int:session_id>/messages', methods=['GET'])
@require_auth
def get_chat_messages(session_id):
    """
    获取指定会话的所有消息（按时间正序）

    响应:
    {
        "status": "success",
        "messages": [
            {
                "id": 1,
                "content": "...",
                "role": "user",
                "msg_type": "text",
                "create_time": "...",
                "audio_path": null
            }
        ]
    }
    """
    db_session = SessionLocal()
    try:
        # 验证会话存在
        session = db_session.query(ChatSession).filter_by(
            id=session_id, is_deleted=False
        ).first()
        if not session:
            raise NotFoundError(ErrorCode.SESSION_NOT_FOUND, f"会话不存在: {session_id}")

        messages = db_session.query(Message).filter_by(
            session_id=session_id
        ).order_by(Message.create_time.asc()).all()

        result = []
        for msg in messages:
            result.append({
                "id": msg.id,
                "content": msg.content,
                "role": msg.role,
                "msg_type": msg.msg_type,
                "create_time": msg.create_time.isoformat() if msg.create_time else None,
                "audio_path": msg.audio_path
            })

        return jsonify({
            "status": "success",
            "messages": result
        })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


@app.route('/api/chat/messages/<int:message_id>', methods=['DELETE'])
@require_auth
def delete_chat_message(message_id):
    """
    删除单条消息（硬删除）

    响应:
        {"status": "success", "message": "消息已删除"}
    """
    db_session = SessionLocal()
    try:
        msg = db_session.query(Message).filter_by(id=message_id).first()
        if not msg:
            raise NotFoundError(ErrorCode.MESSAGE_NOT_FOUND, f"消息不存在: {message_id}")

        db_session.delete(msg)
        db_session.commit()

        return jsonify({
            "status": "success",
            "message": "消息已删除"
        })

    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()


if __name__ == '__main__':
    from service.sql.sql_service import init_db
    from utils.config_loader import get_server_config

    # 初始化数据库（幂等操作，已存在的表不会重复创建）
    init_db()

    server_cfg = get_server_config()

    # 环境变量优先，配置文件兜底
    port = int(os.environ.get('PORT', server_cfg.get('port', 5000)))
    host = os.environ.get('HOST', server_cfg.get('host', '0.0.0.0'))
    debug = os.environ.get('DEBUG', str(server_cfg.get('debug', False))).lower() in ('true', '1', 'yes')

    logger.info(f"[DeskPet] 后端已启动，监听 {host}:{port}，debug={debug}...")
    app.run(host=host, port=port, debug=debug)
