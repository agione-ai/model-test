"""静态耗时与占比测试的模型清单（92xxx 独立号段）、AGIOne 模型契约及测试场景蓝图。"""
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class StaticMockerSpec:
    """单个 92xxx 静态基准 Mock 的完整定义（固定单点分布，零随机抖动）。"""
    code: str
    model: str
    name: str
    protocol: str
    first_token_ms: int
    completion_ms: int
    output_tokens: int
    stream_pacing_mode: str
    min_chunk_param: int
    max_chunk_param: int
    sample_path: str
    agione_protocol_id: str
    agione_endpoint_path: str
    modality: str = 'text'
    is_async: bool = False
    first_token_error: bool = False
    completion_error: bool = False
    profile: str = 'core'  # quick | core | full
    category: str = 'zero_protocol'  # zero_protocol | payload | fixed_baseline | aggregate_member | failover


# 92xxx 独立号段，完全隔离于 0001~0014 内置模拟器及 91001~91005 聚合策略夹具。
STATIC_MOCKERS: Tuple[StaticMockerSpec, ...] = (
    # --- A. 文本三协议 0ms 纯静态基线（流式采用 FIXED_CHUNKS=32 帧零间隔突发） ---
    StaticMockerSpec(
        code='92001',
        model='static-chat-0ms',
        name='Static Bench: OpenAI Chat 0ms',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=128,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=32,
        max_chunk_param=32,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='quick',
        category='zero_protocol',
    ),
    StaticMockerSpec(
        code='92002',
        model='static-responses-0ms',
        name='Static Bench: OpenAI Responses 0ms',
        protocol='OPENAI_RESPONSES',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=128,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=32,
        max_chunk_param=32,
        sample_path='mocker-samples/openai-responses-rich.json',
        agione_protocol_id='openai/responses',
        agione_endpoint_path='/v1/responses',
        profile='core',
        category='zero_protocol',
    ),
    StaticMockerSpec(
        code='92003',
        model='static-anthropic-0ms',
        name='Static Bench: Anthropic Messages 0ms',
        protocol='ANTHROPIC_MESSAGES',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=128,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=32,
        max_chunk_param=32,
        sample_path='mocker-samples/anthropic-messages-rich.json',
        agione_protocol_id='anthropic/messages',
        agione_endpoint_path='/v1/messages',
        profile='core',
        category='zero_protocol',
    ),
    # --- B. 多模态协议 0ms 静态基线（full 模式） ---
    StaticMockerSpec(
        code='92004',
        model='static-volc-image-0ms',
        name='Static Bench: Volc Image 0ms',
        protocol='VOLC_IMAGE_GENERATIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=64,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=1,
        max_chunk_param=1,
        sample_path='mocker-samples/media-rich.json',
        agione_protocol_id='volc/images_generations',
        agione_endpoint_path='/api/v3/images/generations',
        modality='image',
        profile='full',
        category='zero_protocol',
    ),
    StaticMockerSpec(
        code='92005',
        model='static-ali-image-0ms',
        name='Static Bench: Ali Image 0ms',
        protocol='ALI_IMAGE_GENERATIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=64,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=1,
        max_chunk_param=1,
        sample_path='mocker-samples/media-rich.json',
        agione_protocol_id='ali/images_generations',
        agione_endpoint_path='/compatible-mode/v1/images/generations',
        modality='image',
        profile='full',
        category='zero_protocol',
    ),
    StaticMockerSpec(
        code='92006',
        model='static-volc-video-0ms',
        name='Static Bench: Volc Video Task 0ms',
        protocol='VOLC_VIDEO_TASKS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=64,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=1,
        max_chunk_param=1,
        sample_path='mocker-samples/media-rich.json',
        agione_protocol_id='volc/video_tasks',
        agione_endpoint_path='/api/v3/contents/generations/tasks',
        modality='video',
        is_async=True,
        profile='full',
        category='zero_protocol',
    ),
    StaticMockerSpec(
        code='92007',
        model='static-ali-video-0ms',
        name='Static Bench: Ali Video Task 0ms',
        protocol='ALI_VIDEO_TASKS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=64,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=1,
        max_chunk_param=1,
        sample_path='mocker-samples/media-rich.json',
        agione_protocol_id='ali/video_tasks',
        agione_endpoint_path='/api/v1/services/aigc/video-generation/video-synthesis',
        modality='video',
        is_async=True,
        profile='full',
        category='zero_protocol',
    ),
    StaticMockerSpec(
        code='92008',
        model='static-speech-0ms',
        name='Static Bench: MiniMax Speech 0ms',
        protocol='MINIMAX_SPEECH_T2A',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=128,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=16,
        max_chunk_param=16,
        sample_path='mocker-samples/speech-rich.json',
        agione_protocol_id='minimax/t2a_v2',
        agione_endpoint_path='/v1/t2a_v2',
        modality='audio',
        profile='full',
        category='zero_protocol',
    ),
    # --- C. 高频多帧 SSE 与 Tool Call 专项（0ms） ---
    StaticMockerSpec(
        code='92011',
        model='static-chat-burst200',
        name='Static Bench: Chat Burst 200 Chunks 0ms',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=2048,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=200,
        max_chunk_param=200,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='core',
        category='payload',
    ),
    StaticMockerSpec(
        code='92012',
        model='static-chat-tools-0ms',
        name='Static Bench: Chat Tool Call 0ms',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=128,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=16,
        max_chunk_param=16,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='core',
        category='payload',
    ),
    # --- D. 固定常数耗时基准（用于实测真实占比 + 流式过程衰减） ---
    StaticMockerSpec(
        code='92021',
        model='static-chat-fixed-1s-a',
        name='Static Bench: Chat Fixed 200ms/1000ms A',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=200,
        completion_ms=1000,
        output_tokens=256,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=40,
        max_chunk_param=40,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='quick',
        category='fixed_baseline',
    ),
    StaticMockerSpec(
        code='92022',
        model='static-chat-fixed-5s',
        name='Static Bench: Chat Fixed 1000ms/5000ms',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=1000,
        completion_ms=5000,
        output_tokens=512,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=100,
        max_chunk_param=100,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='full',
        category='fixed_baseline',
    ),
    StaticMockerSpec(
        code='92023',
        model='static-chat-fixed-1s-b',
        name='Static Bench: Chat Fixed 200ms/1000ms B',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=200,
        completion_ms=1000,
        output_tokens=256,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=40,
        max_chunk_param=40,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='quick',
        category='fixed_baseline',
    ),
    # --- E. 聚合模型专用 0ms 候选成员与 0ms 故障注入成员 ---
    StaticMockerSpec(
        code='92031',
        model='static-chat-fail-0ms',
        name='Static Bench: Chat Instant Fail 0ms',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=64,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=1,
        max_chunk_param=1,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        first_token_error=True,
        profile='core',
        category='failover',
    ),
    StaticMockerSpec(
        code='92032',
        model='static-chat-0ms-b',
        name='Static Bench: OpenAI Chat 0ms Member B',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=128,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=32,
        max_chunk_param=32,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='quick',
        category='aggregate_member',
    ),
    StaticMockerSpec(
        code='92033',
        model='static-chat-0ms-c',
        name='Static Bench: OpenAI Chat 0ms Member C',
        protocol='OPENAI_CHAT_COMPLETIONS',
        first_token_ms=0,
        completion_ms=0,
        output_tokens=128,
        stream_pacing_mode='FIXED_CHUNKS',
        min_chunk_param=32,
        max_chunk_param=32,
        sample_path='mocker-samples/openai-chat-rich.json',
        agione_protocol_id='openai/chat_completions',
        agione_endpoint_path='/v1/chat/completions',
        profile='quick',
        category='aggregate_member',
    ),
)

MOCKERS_BY_CODE = {item.code: item for item in STATIC_MOCKERS}

# 配置文件层级包含关系：full 包含 core，core 包含 quick。
PROFILE_INCLUDES = {
    'quick': frozenset({'quick'}),
    'core': frozenset({'quick', 'core'}),
    'full': frozenset({'quick', 'core', 'full'}),
}


def mockers_for_profile(profile):
    """返回指定测试档位所需的 92xxx Mock 列表。"""
    allowed = PROFILE_INCLUDES[profile]
    return [item for item in STATIC_MOCKERS if item.profile in allowed]


@dataclass(frozen=True)
class DirectModelBlueprint:
    """AGIOne 直连单模型创建蓝图。"""
    slug: str
    display_name: str
    mocker_code: str
    is_free: int = 1  # 0=免费, 1=Token 计费（AGIOne 约定）
    profile: str = 'core'
    optional: bool = False  # 平台策略不允许时（如私有免费模型受限）可优雅跳过，不阻塞主测试


DIRECT_MODELS: Tuple[DirectModelBlueprint, ...] = (
    # 核心 0ms 对话单模型（收费主基准 + 可选免费对照组）
    DirectModelBlueprint('chat-0ms', 'SB Chat 0ms Paid', '92001', is_free=1, profile='quick'),
    DirectModelBlueprint('chat-0ms-free', 'SB Chat 0ms Free', '92001', is_free=0, profile='core', optional=True),
    DirectModelBlueprint('chat-0ms-b', 'SB Chat 0ms B', '92032', is_free=1, profile='quick'),
    DirectModelBlueprint('chat-0ms-c', 'SB Chat 0ms C', '92033', is_free=1, profile='quick'),
    DirectModelBlueprint('chat-fail-0ms', 'SB Chat Fail 0ms', '92031', is_free=1, profile='core'),
    # 多帧突发 & Tool Call & 固定常数基线
    DirectModelBlueprint('chat-burst200', 'SB Burst200 0ms', '92011', is_free=1, profile='core'),
    DirectModelBlueprint('chat-tools', 'SB Tools 0ms', '92012', is_free=1, profile='core'),
    DirectModelBlueprint('chat-fixed-1s-a', 'SB Fixed 1s A', '92021', is_free=1, profile='quick'),
    DirectModelBlueprint('chat-fixed-1s-b', 'SB Fixed 1s B', '92023', is_free=1, profile='quick'),
    DirectModelBlueprint('chat-fixed-5s', 'SB Fixed 5s', '92022', is_free=1, profile='full'),
    # 文本其余协议（OpenAI Responses / Anthropic Messages）
    DirectModelBlueprint('responses-0ms', 'SB Responses 0ms', '92002', is_free=1, profile='core'),
    DirectModelBlueprint('anthropic-0ms', 'SB Anthropic 0ms', '92003', is_free=1, profile='core'),
)


@dataclass(frozen=True)
class AggregateModelBlueprint:
    """AGIOne 聚合模型创建蓝图（所有健康成员耗时严格对称，隔离模型自身方差）。"""
    slug: str
    label: str
    route_strategy: int
    member_slugs: Tuple[str, ...]
    weights: Tuple[int, ...]
    profile: str = 'core'


AGGREGATE_MODELS: Tuple[AggregateModelBlueprint, ...] = (
    AggregateModelBlueprint('agg-rr-0ms', '轮巡聚合(0ms)', 5, ('chat-0ms', 'chat-0ms-b', 'chat-0ms-c'), (1, 1, 1), 'quick'),
    AggregateModelBlueprint('agg-price-0ms', '价格优先聚合(0ms)', 1, ('chat-0ms', 'chat-0ms-b', 'chat-0ms-c'), (1, 4, 8), 'core'),
    AggregateModelBlueprint('agg-success-0ms', '成功率优先聚合(0ms)', 2, ('chat-0ms', 'chat-0ms-b', 'chat-0ms-c'), (1, 1, 1), 'core'),
    AggregateModelBlueprint('agg-exp-0ms', '体验优先聚合(0ms)', 3, ('chat-0ms', 'chat-0ms-b', 'chat-0ms-c'), (1, 1, 1), 'core'),
    AggregateModelBlueprint('agg-random-0ms', '加权随机聚合(0ms)', 4, ('chat-0ms', 'chat-0ms-b', 'chat-0ms-c'), (1, 4, 8), 'core'),
    # Failover 故障切换聚合：价格优先下首选权重 1 的 0ms 必败模型，触发秒级故障转移到 0ms 健康模型。
    AggregateModelBlueprint('agg-failover-0ms', '故障转移聚合(0ms)', 1, ('chat-fail-0ms', 'chat-0ms'), (1, 10), 'core'),
    # 固定 1s 耗时双成员轮巡聚合：用于直接测量真实业务耗时下的聚合网关占比。
    AggregateModelBlueprint('agg-fixed-1s', '固定1s轮巡聚合', 5, ('chat-fixed-1s-a', 'chat-fixed-1s-b'), (1, 1), 'quick'),
)


def direct_models_for_profile(profile):
    allowed = PROFILE_INCLUDES[profile]
    return [item for item in DIRECT_MODELS if item.profile in allowed]


def aggregate_models_for_profile(profile):
    allowed = PROFILE_INCLUDES[profile]
    return [item for item in AGGREGATE_MODELS if item.profile in allowed]


# 用于将 0ms 绝对净开销映射为不同真实模型档位下“等效耗时占比”的参考基准（ms）。
REAL_MODEL_TIERS: Tuple[Tuple[str, float, float], ...] = (
    ('极速小模型 (TTFT 200ms / E2E 800ms)', 200.0, 800.0),
    ('常规对话模型 (TTFT 500ms / E2E 3000ms)', 500.0, 3000.0),
    ('长文本输出 (TTFT 800ms / E2E 8000ms)', 800.0, 8000.0),
    ('深度推理模型 (TTFT 3000ms / E2E 20000ms)', 3000.0, 20000.0),
)
