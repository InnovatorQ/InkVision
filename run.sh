#!/bin/bash

# ==========================================
# 诗词配画应用启动脚本
# 功能：自动读取API密钥并启动Flask应用
# 作者：AI Assistant
# 版本：1.0
# ==========================================

echo "=== 诗词配画应用启动脚本 ==="

# API密钥文件路径
ACCESS_KEY_FILE="AccessKey.txt"

# 检查API密钥文件是否存在
if [[ -f "$ACCESS_KEY_FILE" ]]; then
    echo "✅ 找到API密钥文件: $ACCESS_KEY_FILE"
    
    # 从文件中读取各个API密钥
    # 读取即梦AI的AccessKeyId
    JIMENG_API_ID=$(grep "AccessKeyId:" "$ACCESS_KEY_FILE" | cut -d' ' -f2)
    # 读取即梦AI的SecretAccessKey
    JIMENG_API_SECRET=$(grep "SecretAccessKey:" "$ACCESS_KEY_FILE" | cut -d' ' -f2)
    # 读取DeepSeek的API密钥
    DEEPSEEK_API_KEY=$(grep "DeepSeekApiKey:" "$ACCESS_KEY_FILE" | cut -d' ' -f2)
    
    # 验证所有必需的API密钥是否都已读取成功
    if [[ -n "$JIMENG_API_ID" && -n "$JIMENG_API_SECRET" && -n "$DEEPSEEK_API_KEY" ]]; then
        # 导出环境变量供Python应用使用
        export JIMENG_API_ID="$JIMENG_API_ID"
        export JIMENG_API_SECRET="$JIMENG_API_SECRET"
        export DEEPSEEK_API_KEY="$DEEPSEEK_API_KEY"
        
        echo "✅ 成功加载API密钥"
        # 显示密钥的前10个字符（用于确认但不泄露完整密钥）
        echo "   AccessKeyId: ${JIMENG_API_ID:0:10}..."
        echo "   SecretAccessKey: ${JIMENG_API_SECRET:0:10}..."
        echo "   DeepSeekApiKey: ${DEEPSEEK_API_KEY:0:10}..."
    else
        echo "❌ 无法从文件中解析API密钥"
        echo "请检查文件格式是否正确"
        exit 1
    fi
else
    echo "❌ 未找到API密钥文件: $ACCESS_KEY_FILE"
    echo "请确保文件存在并包含以下格式的内容："
    echo "AccessKeyId: 你的AccessKeyId"
    echo "SecretAccessKey: 你的SecretAccessKey"
    echo "DeepSeekApiKey: 你的DeepSeekApiKey"
    exit 1
fi

# 设置其他环境变量（如果需要）

echo "正在安装依赖..."
# 安装Python依赖包
pip install -r requirements.txt

echo "启动Flask应用..."
# 启动Python Flask应用
python app.py
