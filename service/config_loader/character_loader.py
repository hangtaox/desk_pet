import yaml
import json
import os
from utils.logger import logger

class ConfigLoader:
    def __init__(self, config_filename="character_prompts.yaml", few_shot_filename="few_shot.json"):
        self.prompts = {}
        self.few_shots = {}
        
        # 获取项目根目录（desk_pet/）
        # 当前文件路径: service/config_loader/character_loader.py
        # 需要向上退两级到项目根目录
        current_file_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.abspath(os.path.join(current_file_dir, "..", ".."))
        
        # 配置文件路径（相对于项目根目录）
        self.config_path = os.path.join(project_root, "assets", "character_prompts", config_filename)
        self.few_shot_path = os.path.join(project_root, "assets", "character_prompts", few_shot_filename)
        
        self.load_config()
        self.load_few_shot()
    
    def load_few_shot(self):
        """加载few-shot对话示例"""
        if not os.path.exists(self.few_shot_path):
            logger.warning(f"Few-shot文件不存在: {self.few_shot_path}")
            return
        
        with open(self.few_shot_path, 'r', encoding='utf-8') as file:
            self.few_shots = json.load(file)
    
    def load_config(self):
        """加载YAML配置文件"""
        if not os.path.exists(self.config_path):
            # 打印出来看看它到底在哪里找，方便调试
            logger.info(f"正在尝试加载路径: {self.config_path}")
            raise FileNotFoundError(f"配置文件 {self.config_path} 不存在")
        
        with open(self.config_path, 'r', encoding='utf-8') as file:
            data = yaml.safe_load(file)
        
        if data:
            self.prompts = data
    
    def get_prompt(self, character_name):
        """获取指定角色的prompt"""
        if character_name in self.prompts:
            return self.prompts[character_name].get('prompt', '')
        return None
    
    def get_character_info(self, character_name):
        """获取指定角色的所有信息"""
        return self.prompts.get(character_name)
    
    def list_characters(self):
        """列出所有可用角色"""
        return list(self.prompts.keys())
    def get_tts_config(self, character_name):
        """获取指定角色的 TTS 配置"""
        if character_name in self.prompts:
            return self.prompts[character_name].get('tts_config', None)
        return None

    def get_tts_voice_profile(self, character_key):
        """获取角色的 TTS 语音参数生成 prompt 模板"""
        char = self.prompts.get(character_key, {})
        return char.get('tts_voice_profile', '')

    def get_character_name(self, character_key):
        """获取角色显示名称"""
        char = self.prompts.get(character_key, {})
        return char.get('name', character_key)
    
    def get_few_shot(self, character_name):
        """获取指定角色的few-shot示例"""
        return self.few_shots.get(character_name, [])
    
    def get_all_characters_data(self):
        """获取所有角色的完整数据（用于初始化数据库）"""
        data = []
        for char_key in self.list_characters():
            char_data = {
                'char_key': char_key,
                'name': self.prompts[char_key].get('name', char_key),
                'system_prompt': self.get_prompt(char_key),
                'few_shots': self.get_few_shot(char_key)
            }
            data.append(char_data)
        return data

# 创建全局配置加载器实例
config_loader = ConfigLoader()

# 导出的变量
YOIMIYA_PROMPT = config_loader.get_prompt('yoimiya')
NAHIDA_PROMPT = config_loader.get_prompt('nahida')

# 也可以导出整个角色字典
CHARACTER_PROMPTS = {
    name: config_loader.get_prompt(name) 
    for name in config_loader.list_characters()
}