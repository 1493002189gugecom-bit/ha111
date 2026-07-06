# OOL 语音智能家居助手

OOL 是一个运行在 Windows 上的本地语音助手。它负责录音、语音识别、
说话人识别和意图分析，并通过 Home Assistant 查询天气、读取设备状态或
控制设备。

当前项目已经具备真实语音管线、Home Assistant 接口和本地仿真能力。仿真
模块与真实设备接口分离，后续接入真实设备时不需要重写语音处理流程。

## 当前功能

- Silero VAD 自动检测开始说话和结束说话。
- SenseVoiceSmall 完成中文语音识别、语言识别、情绪识别和声音事件识别。
- DeepSeek 将自然语言转换为结构化智能家居意图。
- Home Assistant 执行设备控制、状态查询和天气查询。
- Edge TTS 播放中文回复，可通过环境变量关闭。
- SpeechBrain ECAPA 支持本地声纹识别。
- 标准声纹注册模式录制 5 段语音，自动筛选后写入声纹库。
- 支持说话人配置、权限控制和个性化温度范围。
- 支持文本命令、单次语音测试和 Home Assistant 仿真。
- 控制台显示经过清理的 ASR、说话人、情绪、事件、意图和最终结果。

## 使用的模型

| 模型或服务 | 用途 |
| --- | --- |
| Silero VAD | 判断何时开始和停止录音 |
| SenseVoiceSmall | 语音转文字、语言、情绪和声音事件识别 |
| SpeechBrain ECAPA-TDNN | 提取声纹并识别已注册说话人 |
| DeepSeek Chat | 识别设备控制、查询、天气和历史意图 |
| Edge TTS | 将最终回复转换为中文语音 |

SenseVoiceSmall 当前可保留以下原始情绪标签：

```text
HAPPY SAD ANGRY NEUTRAL FEARFUL DISGUSTED SURPRISED OTHER EMO_UNKNOWN
```

情绪只改变当前一轮回复的表达方式，不会改变意图、设备、服务或控制参数。

声音事件支持：

```text
Speech BGM Laughter Applause Cry Sneeze Breath Cough Sing Speech_Noise
```

明显事件会显示为 `[EVENT] 笑声` 等信息。普通 `Speech` 会保留在结果中，
但不会显示，以免控制台过于杂乱。声音事件目前不会触发设备控制。

## 环境要求

- Windows 10/11 x64
- Python 3.11 或兼容版本
- 麦克风
- 可访问 DeepSeek API
- Home Assistant；仅做仿真时可以使用项目自带模拟器
- FFmpeg，用于 Edge TTS 音频播放

## 安装

进入项目目录：

```powershell
cd D:\dac\ool
```

建议创建独立虚拟环境：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

退出虚拟环境：

```powershell
deactivate
```

如果 PowerShell 阻止激活脚本，可在当前终端临时放行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

首次运行 SenseVoiceSmall 和 SpeechBrain 时可能下载模型文件。SenseVoiceSmall
体积约为 900 MB，下载完成后会从本地缓存加载，不是每次重新下载。

## 配置

在 `D:\dac\ool` 下创建 `.env`：

```env
DEEPSEEK_API_KEY=你的_DeepSeek_API_Key
DEEPSEEK_API_URL=https://api.deepseek.com/v1/chat/completions

HOME_ASSISTANT_URL=http://localhost:8123
HOME_ASSISTANT_TOKEN=你的_Home_Assistant_长期访问令牌
WEATHER_ENTITY_ID=weather.forecast_wo_de_jia

ASR_ENGINE=sensevoice
TTS_ENABLED=true
CONSOLE_OUTPUT=true

SPEAKER_ID_ENABLED=true
SPEAKER_PROVIDER=placeholder
DEFAULT_SPEAKER_ID=user_a
SPEAKER_MATCH_THRESHOLD=0.65
```

常用配置：

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `ASR_ENGINE` | `sensevoice` | 使用 SenseVoice；旧 Whisper 路径仍保留 |
| `TTS_ENABLED` | `true` | 是否播放语音回复 |
| `CONSOLE_OUTPUT` | `true` | 是否显示管线结果 |
| `WEATHER_ENTITY_ID` | `weather.forecast_wo_de_jia` | HA 天气实体 |
| `SPEAKER_PROVIDER` | `placeholder` | `placeholder` 或 `local_embedding` |
| `DEFAULT_SPEAKER_ID` | `user_a` | 占位识别模式的默认说话人 |
| `SPEAKER_MATCH_THRESHOLD` | `0.65` | 本地声纹匹配阈值 |

临时关闭 TTS：

```powershell
$env:TTS_ENABLED="false"
python main.py
```

PowerShell 的 `$env:...` 只影响当前终端。关闭终端后会恢复 `.env` 或系统环境
变量中的配置。

## 运行

必须先进入包含 `main.py` 的目录：

```powershell
cd D:\dac\ool
python main.py
```

也可以在任意目录直接运行：

```powershell
python D:\dac\ool\main.py
```

使用 `Ctrl+C` 退出。

正常语音流程：

```text
麦克风
  -> Silero VAD
  -> SenseVoiceSmall
  -> 声纹识别
  -> DeepSeek 意图识别
  -> Home Assistant
  -> Edge TTS
```

典型控制台输出：

```text
[ASR] 今天天气怎么样？
[SPEAKER] user_a (local_embedding, 0.83)
[EMOTION] 中性 -> 正常回应
[INTENT] {"type": "weather", "confidence": 0.95}
[RESULT] 当前天气：下雨，温度 26.2°C，湿度 87%。
```

如果检测到明显声音事件，还会显示：

```text
[EVENT] 咳嗽
```

## 快速测试

### 文本命令

跳过麦克风和 ASR，直接测试 DeepSeek、Home Assistant 和回复流程：

```powershell
python text_command.py "打开挂灯"
python text_command.py "今天天气怎么样"
```

### 单次语音测试

录制并处理一条语音后自动退出：

```powershell
python voice_simulation.py
```

关闭这次测试的语音播放：

```powershell
python voice_simulation.py --no-tts
```

### Home Assistant 仿真

启动项目自带的交互式 HA 模拟器：

```powershell
python ha_simulator.py
```

模拟服务监听 `http://localhost:18123`。需要让其他入口连接模拟服务时，将
当前终端或 `.env` 中的地址改为：

```powershell
$env:HOME_ASSISTANT_URL="http://localhost:18123"
```

仿真设备包括：

- `input_boolean.guadeng`：挂灯
- `input_boolean.kongtiao`：空调

## 声纹注册和识别

默认 `SPEAKER_PROVIDER=placeholder` 只返回占位说话人。正式使用本地声纹前，
先运行标准注册：

```powershell
python standard_speaker_enrollment.py user_a
```

程序会录制 5 段语音，检查时长、音量、静音比例和削波，只选择质量较好的
样本写入 `speaker_voiceprints.json`。

注册完成后，在 `.env` 中启用本地声纹：

```env
SPEAKER_ID_ENABLED=true
SPEAKER_PROVIDER=local_embedding
DEFAULT_SPEAKER_ID=user_a
```

也可以使用已有 WAV 文件注册：

```powershell
python speaker_enrollment.py user_a voice\a.wav voice\b.wav voice\c.wav
```

注册时尽量在安静环境中使用自然语气。声纹识别用于区分已注册用户，不应作为
高风险操作的唯一身份认证依据。

## Home Assistant 配置

项目当前在 `hamap.py` 中配置了两个实体：

```python
DEVICE_MAP = {
    "挂灯": "input_boolean.guadeng",
    "空调": "input_boolean.kongtiao",
}
```

若接入真实设备，需要：

1. 先在 Home Assistant 中成功添加设备或集成。
2. 在 HA 开发者工具的“状态”页面确认真实 `entity_id`。
3. 修改 `hamap.py` 中的 `DEVICE_MAP` 和 `DEVICE_CAPABILITIES`。
4. 确认 `DOMAIN_ACTION_SERVICES` 支持该实体的域和操作。

天气查询需要在 Home Assistant 中存在天气实体，并将其 ID 写入
`WEATHER_ENTITY_ID`。

## 项目结构

```text
ool/
|-- main.py                         主语音助手入口
|-- silero_vad_recorder.py          Silero VAD 录音
|-- sensevoice_asr.py               SenseVoice 识别与富标签解析
|-- emotion_response.py             情绪到回复策略的确定性映射
|-- audio_event.py                  声音事件上下文和显示
|-- speaker_recognition.py          说话人识别入口
|-- speaker_registry.py             声纹库和匹配
|-- standard_speaker_enrollment.py  五段式标准声纹注册
|-- LLM.py                          DeepSeek 意图识别
|-- command_processor.py            权限、设备、天气和历史流程
|-- control.py                      Home Assistant 设备控制
|-- status_query.py                 设备状态查询
|-- weather_query.py                天气查询
|-- TTS.py                          Edge TTS
|-- hamap.py                        设备和能力映射
|-- ha_simulator.py                 Home Assistant 本地模拟器
|-- text_command.py                 单次文本测试入口
|-- voice_simulation.py             单次语音测试入口
|-- config.py                       环境变量配置
|-- requirements.txt                Python 依赖
`-- logs/                           运行日志
```

## 常见问题

### 找不到 `main.py`

下面的错误表示当前目录不正确：

```text
can't open file 'D:\dac\main.py'
```

运行：

```powershell
cd D:\dac\ool
python main.py
```

### SenseVoice 看起来又在下载

先检查日志中的目标目录。如果目录中已有完整模型，后续通常只是加载。若环境
变量、缓存目录或 Python 环境发生变化，ModelScope 可能使用另一份缓存。

当前终端指定缓存目录：

```powershell
$env:MODELSCOPE_CACHE="D:\dac\model_cache\modelscope"
python main.py
```

永久设置用户环境变量：

```powershell
[Environment]::SetEnvironmentVariable(
    "MODELSCOPE_CACHE",
    "D:\dac\model_cache\modelscope",
    "User"
)
```

永久设置后需要重新打开 PowerShell。

### 麦克风没有声音

- 检查 Windows 麦克风权限。
- 确认输入设备和采样率可用。
- 查看 `logs/` 中的错误信息。
- 关闭占用麦克风的其他程序。

### DeepSeek 请求失败

- 检查 `DEEPSEEK_API_KEY`。
- 检查网络和 API 地址。
- 确认密钥没有多余空格或引号。

### Home Assistant 控制失败

- 检查 `HOME_ASSISTANT_URL` 和长期访问令牌。
- 确认电脑能访问 HA 地址。
- 确认 `hamap.py` 中的实体 ID 与 HA 完全一致。
- 在 HA 开发者工具中手动调用对应服务验证设备。

## 测试

需要集中验证项目时运行：

```powershell
python -m unittest discover -v
```

编译检查：

```powershell
python -m py_compile main.py sensevoice_asr.py emotion_response.py audio_event.py
```
