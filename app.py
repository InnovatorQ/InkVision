"""
诗词文生图系统 - 主应用文件
功能：将用户输入的诗词通过DeepSeek AI分析后，使用即梦AI生成对应的艺术画作
作者：AI Assistant
版本：1.0
"""

from flask import Flask, request, jsonify, render_template
from flask_sqlalchemy import SQLAlchemy
import requests
import base64
import os
import json
import hashlib
import hmac
from datetime import datetime

# Flask应用初始化
app = Flask(__name__)

# 数据库配置
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///poetry_art.db'  # SQLite数据库文件路径
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False  # 禁用SQLAlchemy事件系统以节省资源

# 数据库实例
db = SQLAlchemy(app)

# 数据库模型 - 生成记录表
class GenerationRecord(db.Model):
    """
    诗词画作生成记录模型
    存储用户输入的诗词、AI分析的画风描述、生成的图片URL等信息
    """
    id = db.Column(db.Integer, primary_key=True)  # 主键ID
    poetry_text = db.Column(db.Text, nullable=False)  # 诗词文本内容
    style_description = db.Column(db.Text)  # DeepSeek生成的画风描述
    image_url = db.Column(db.String(500))  # 生成的图片URL
    created_at = db.Column(db.DateTime, default=datetime.utcnow)  # 创建时间

# DeepSeek API调用函数
def get_poetry_style(poetry_text):
    """
    调用DeepSeek API分析诗词并生成画风描述
    
    Args:
        poetry_text (str): 用户输入的诗词文本
    
    Returns:
        str: DeepSeek生成的详细画风描述，用作即梦AI的prompt
    
    功能：
        1. 使用指定的prompt模板调用DeepSeek API
        2. 让AI分析诗词内容并生成适合的绘画提示词
        3. 返回详细的画风、风格和画面描述
        4. 如果API调用失败，返回默认的画风描述
    """
    # 从环境变量获取DeepSeek API密钥
    api_key = os.getenv("DEEPSEEK_API_KEY")
    
    if not api_key:
        # 如果没有API密钥，返回默认风格
        print("警告: 未设置DeepSeek API密钥，使用默认画风")
        return "中国古典山水画风格，水墨淡彩，远山如黛，近水含烟，意境悠远深邃"
    
    try:
        # DeepSeek API配置
        url = "https://api.deepseek.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        # 构造prompt，使用指定的模板
        prompt = f'你现在是一位AI绘图师，需要"{poetry_text}"绘画出来，请根据即梦AI将每句诗词的提示词写出来，需要有说明画风，风格，以及详细的描述画面且所有画风一致'
        
        # 构造请求数据
        data = {
            "model": "deepseek-chat",  # 使用deepseek-chat模型
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 500,  # 限制返回长度
            "temperature": 0.7  # 控制创造性，0.7为适中值
        }
        
        # 发送请求
        response = requests.post(url, headers=headers, json=data)
        
        if response.status_code == 200:
            result = response.json()
            return result['choices'][0]['message']['content'].strip()
        else:
            raise Exception(f"DeepSeek API调用失败: {response.status_code}")
            
    except Exception as e:
        print(f"DeepSeek API调用失败: {e}")
        # 返回默认风格描述
        return "中国古典山水画风格，水墨淡彩，远山如黛，近水含烟，意境悠远深邃"

def jimeng_api_request(access_key, secret_key, query_params, body_params):
    """
    即梦API请求签名和调用函数
    
    Args:
        access_key (str): 火山引擎访问密钥ID
        secret_key (str): 火山引擎访问密钥Secret
        query_params (dict): URL查询参数
        body_params (dict): 请求体参数
    
    Returns:
        dict: API响应的JSON数据
    
    功能：
        1. 实现火山引擎V4签名算法
        2. 构造HTTP请求头
        3. 发送POST请求到即梦API
        4. 返回解析后的JSON响应
    """
    # API服务配置
    method = 'POST'
    host = 'visual.volcengineapi.com'
    region = 'cn-north-1'
    endpoint = 'https://visual.volcengineapi.com'
    service = 'cv'
    
    def sign(key, msg):
        """HMAC-SHA256签名函数"""
        return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()
    
    def getSignatureKey(key, dateStamp, regionName, serviceName):
        """生成签名密钥"""
        kDate = sign(key.encode('utf-8'), dateStamp)
        kRegion = sign(kDate, regionName)
        kService = sign(kRegion, serviceName)
        kSigning = sign(kService, 'request')
        return kSigning
    
    def formatQuery(parameters):
        """格式化查询参数"""
        request_parameters_init = ''
        for key in sorted(parameters):
            request_parameters_init += key + '=' + parameters[key] + '&'
        return request_parameters_init[:-1]
    
    # 获取当前时间戳
    t = datetime.utcnow()
    current_date = t.strftime('%Y%m%dT%H%M%SZ')
    datestamp = t.strftime('%Y%m%d')
    
    # 构造请求参数
    canonical_uri = '/'
    canonical_querystring = formatQuery(query_params)
    req_body = json.dumps(body_params)
    
    # 构造签名所需的头部信息
    signed_headers = 'content-type;host;x-content-sha256;x-date'
    payload_hash = hashlib.sha256(req_body.encode('utf-8')).hexdigest()
    content_type = 'application/json'
    
    # 构造规范化头部
    canonical_headers = f'content-type:{content_type}\nhost:{host}\nx-content-sha256:{payload_hash}\nx-date:{current_date}\n'
    
    # 构造规范化请求
    canonical_request = f'{method}\n{canonical_uri}\n{canonical_querystring}\n{canonical_headers}\n{signed_headers}\n{payload_hash}'
    
    # 构造签名字符串
    algorithm = 'HMAC-SHA256'
    credential_scope = f'{datestamp}/{region}/{service}/request'
    string_to_sign = f'{algorithm}\n{current_date}\n{credential_scope}\n{hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()}'
    
    # 生成签名
    signing_key = getSignatureKey(secret_key, datestamp, region, service)
    signature = hmac.new(signing_key, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()
    
    # 构造授权头部
    authorization_header = f'{algorithm} Credential={access_key}/{credential_scope}, SignedHeaders={signed_headers}, Signature={signature}'
    
    # 构造请求头
    headers = {
        'X-Date': current_date,
        'Authorization': authorization_header,
        'X-Content-Sha256': payload_hash,
        'Content-Type': content_type
    }
    
    # 发送请求
    request_url = f'{endpoint}?{canonical_querystring}'
    response = requests.post(request_url, headers=headers, data=req_body)
    return response.json()

# 即梦AI文生图函数
def generate_image_with_prompt(prompt):
    """
    使用即梦AI根据prompt生成图像
    
    Args:
        prompt (str): DeepSeek生成的详细绘画提示词
    
    Returns:
        str: 生成的图片URL或base64数据，失败时返回占位图URL
    
    功能：
        1. 提交文生图任务到即梦AI
        2. 轮询查询任务状态直到完成
        3. 返回生成的图片URL或base64数据
        4. 处理各种错误情况并提供占位图
    """
    # 从环境变量获取即梦API密钥
    api_id = os.getenv("JIMENG_API_ID")
    api_secret = os.getenv("JIMENG_API_SECRET")
    
    if not api_id or not api_secret:
        print("警告: 未设置即梦AI API密钥")
        return 'https://via.placeholder.com/512x512?text=请设置API密钥'
    
    try:
        # 第一步：提交任务
        submit_query = {
            'Action': 'CVSync2AsyncSubmitTask',  # 异步提交任务接口
            'Version': '2022-08-31'  # API版本
        }
        
        submit_body = {
            "req_key": "jimeng_t2i_v40",  # 即梦文生图模型标识
            "prompt": prompt,  # DeepSeek生成的绘画提示词
            "size": 4194304,  # 图片面积 (2048*2048)
            "force_single": True  # 强制生成单张图片
        }
        
        # 调用即梦API提交任务
        submit_resp = jimeng_api_request(api_id, api_secret, submit_query, submit_body)
        
        if submit_resp.get('code') != 10000:
            raise Exception(f"提交任务失败: {submit_resp}")
        
        # 获取任务ID
        task_id = submit_resp['data']['task_id']
        print(f"任务已提交，任务ID: {task_id}")
        
        # 第二步：轮询查询结果
        import time
        for attempt in range(30):  # 最多尝试30次，每次间隔2秒
            query_query = {
                'Action': 'CVSync2AsyncGetResult',  # 异步查询结果接口
                'Version': '2022-08-31'
            }
            
            query_body = {
                "req_key": "jimeng_t2i_v40",
                "task_id": task_id,
                "req_json": json.dumps({"return_url": True})  # 请求返回图片URL
            }
            
            # 查询任务状态
            query_resp = jimeng_api_request(api_id, api_secret, query_query, query_body)
            
            if query_resp.get('code') != 10000:
                raise Exception(f"查询结果失败: {query_resp}")
            
            status = query_resp['data']['status']
            print(f"任务状态: {status} (尝试 {attempt + 1}/30)")
            
            if status == 'done':
                # 任务完成，返回结果
                if query_resp['data'].get('image_urls'):
                    print("图片生成成功，返回URL")
                    return query_resp['data']['image_urls'][0]
                elif query_resp['data'].get('binary_data_base64'):
                    print("图片生成成功，返回base64数据")
                    return f"data:image/png;base64,{query_resp['data']['binary_data_base64'][0]}"
            elif status in ['not_found', 'expired']:
                raise Exception(f"任务状态异常: {status}")
            
            # 等待2秒后继续查询
            time.sleep(2)
        
        raise Exception("任务超时，请稍后重试")
        
    except Exception as e:
        print(f"即梦API调用失败: {e}")
        return generate_placeholder_image("", prompt)

def generate_placeholder_image(poetry_text, style_description):
    """
    生成占位图片URL（当API调用失败时使用）
    
    Args:
        poetry_text (str): 诗词文本（用于生成个性化占位图）
        style_description (str): 画风描述
    
    Returns:
        str: 占位图片的URL
    
    功能：
        1. 根据诗词内容生成个性化的占位图
        2. 使用多个占位图服务提供备选方案
        3. 确保即使在API失败时也能提供视觉反馈
    """
    import urllib.parse
    
    # 创建包含诗词内容的占位图文本
    text = f"诗词: {poetry_text[:20]}{'...' if len(poetry_text) > 20 else ''}"
    encoded_text = urllib.parse.quote(text)
    
    # 使用不同的占位图服务，提供更好的视觉效果
    placeholder_services = [
        f"https://via.placeholder.com/512x512/4a90e2/ffffff?text={encoded_text}",
        f"https://dummyimage.com/512x512/4a90e2/ffffff&text={encoded_text}",
        f"https://picsum.photos/512/512?random={hash(poetry_text) % 1000}"
    ]
    
    # 根据诗词内容选择不同的占位图
    index = hash(poetry_text) % len(placeholder_services)
    return placeholder_services[index]

# ==================== 路由处理函数 ====================

@app.route('/')
def index():
    """
    主页路由 - 渲染前端界面
    
    Returns:
        str: 渲染后的HTML页面
    """
    return render_template('index.html')

@app.route('/generate', methods=['POST'])
def generate():
    """
    图像生成路由 - 处理诗词文生图请求
    
    接收JSON格式的POST请求，包含poetry_text字段
    
    Returns:
        JSON: 包含image_url, style_description, record_id的响应
    
    处理流程：
        1. 获取用户输入的诗词
        2. 调用DeepSeek API分析诗词并生成画风描述
        3. 使用即梦AI根据描述生成图像
        4. 保存记录到数据库
        5. 返回结果给前端
    """
    # 从请求中获取诗词文本
    poetry_text = request.json.get('poetry_text', '')
    
    # 获取画风描述（DeepSeek AI分析）
    style_description = get_poetry_style(poetry_text)
    
    # 生成图像，直接使用DeepSeek生成的完整prompt
    image_url = generate_image_with_prompt(style_description)
    
    # 保存生成记录到数据库
    record = GenerationRecord(
        poetry_text=poetry_text,
        style_description=style_description,
        image_url=image_url
    )
    db.session.add(record)
    db.session.commit()
    
    # 返回结果
    return jsonify({
        'image_url': image_url,
        'style_description': style_description,
        'record_id': record.id
    })

@app.route('/history')
def history():
    """
    历史记录查询路由 - 支持搜索功能
    
    Query参数:
        search (str, 可选): 搜索关键词，用于过滤诗词内容
    
    Returns:
        JSON: 包含历史记录列表的响应
    
    功能：
        1. 支持按诗词内容搜索
        2. 按创建时间倒序排列
        3. 限制返回最近20条记录
    """
    # 获取搜索参数
    search = request.args.get('search', '')
    
    if search:
        # 如果有搜索关键词，进行模糊匹配
        records = GenerationRecord.query.filter(
            GenerationRecord.poetry_text.contains(search)
        ).order_by(GenerationRecord.created_at.desc()).limit(20).all()
    else:
        # 否则返回所有记录
        records = GenerationRecord.query.order_by(GenerationRecord.created_at.desc()).limit(20).all()
    
    # 转换为JSON格式返回
    return jsonify([{
        'id': r.id,
        'poetry_text': r.poetry_text,
        'style_description': r.style_description,
        'image_url': r.image_url,
        'created_at': r.created_at.isoformat()
    } for r in records])

@app.route('/history/<int:record_id>', methods=['DELETE'])
def delete_record(record_id):
    """
    删除单个历史记录路由
    
    Args:
        record_id (int): 要删除的记录ID
    
    Returns:
        JSON: 删除操作结果
    
    功能：
        1. 根据ID查找记录
        2. 删除记录并提交事务
        3. 返回操作结果
    """
    # 查找记录，如果不存在则返回404
    record = GenerationRecord.query.get_or_404(record_id)
    
    # 删除记录
    db.session.delete(record)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/history/batch', methods=['DELETE'])
def batch_delete():
    """
    批量删除历史记录路由
    
    请求体:
        JSON格式，包含ids字段（记录ID数组）
    
    Returns:
        JSON: 批量删除操作结果
    
    功能：
        1. 接收要删除的记录ID列表
        2. 批量删除指定记录
        3. 返回删除的记录数量
    """
    # 从请求体获取要删除的ID列表
    ids = request.json.get('ids', [])
    
    if ids:
        # 批量删除指定ID的记录
        GenerationRecord.query.filter(GenerationRecord.id.in_(ids)).delete()
        db.session.commit()
    
    return jsonify({'success': True, 'deleted': len(ids)})

# ==================== 应用启动 ====================

if __name__ == '__main__':
    """
    应用启动入口
    
    功能：
        1. 创建数据库表（如果不存在）
        2. 启动Flask开发服务器
        3. 启用调试模式，监听端口5001
    """
    with app.app_context():
        # 创建所有数据库表
        db.create_all()
        print("数据库表创建完成")
    
    # 启动Flask应用
    print("启动诗词文生图系统...")
    print("访问地址: http://localhost:5001")
    app.run(debug=True, port=5001)
