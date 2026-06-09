from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..models.manager import ModelInfo, ModelManager
from ..skills.manager import Skill, SkillManager

router = APIRouter(prefix="/admin", tags=["admin"])

skill_manager = SkillManager()
model_manager = ModelManager()


class CreateSkillRequest(BaseModel):
    """创建技能请求模型"""
    name: str
    description: str = ""
    tags: List[str] = []
    content: str = ""


@router.get("/skills", response_model=List[Skill])
async def get_skills():
    """获取所有技能列表"""
    return skill_manager.get_skills()


@router.get("/skills/{name}", response_model=Skill)
async def get_skill(name: str):
    """获取单个技能"""
    skill = skill_manager.get_skill(name)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    return skill


@router.post("/skills", response_model=Skill)
async def create_skill(request: CreateSkillRequest):
    """创建新技能（标准 SKILL.md 格式）"""
    try:
        return skill_manager.add_skill(
            name=request.name,
            content=request.content,
            description=request.description,
            tags=request.tags
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/skills/{name}", response_model=Skill)
async def update_skill(
    name: str,
    description: str = None,
    enabled: bool = None,
    tags: List[str] = None
):
    """更新技能"""
    updates = {}
    if description is not None:
        updates["description"] = description
    if enabled is not None:
        updates["enabled"] = enabled
    if tags is not None:
        updates["tags"] = tags

    try:
        return skill_manager.update_skill(name, **updates)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/skills/{name}")
async def delete_skill(name: str):
    """删除技能"""
    success = skill_manager.delete_skill(name)
    if not success:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"message": "Skill deleted successfully"}


@router.post("/skills/{name}/enable")
async def enable_skill(name: str):
    """启用技能"""
    success = skill_manager.enable_skill(name)
    if not success:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"message": "Skill enabled"}


@router.post("/skills/{name}/disable")
async def disable_skill(name: str):
    """禁用技能"""
    success = skill_manager.disable_skill(name)
    if not success:
        raise HTTPException(status_code=404, detail="Skill not found")
    return {"message": "Skill disabled"}


@router.post("/skills/reload")
async def reload_skills():
    """重新加载所有技能文件"""
    skill_manager.reload_skills()
    return {"message": "Skills reloaded", "count": len(skill_manager.get_skills())}


@router.get("/models", response_model=List[ModelInfo])
async def get_models(refresh: bool = False):
    """获取所有模型列表"""
    return await model_manager.list_models(refresh=refresh)


@router.get("/models/current")
async def get_current_model():
    """获取当前使用的模型"""
    return {"model": model_manager.get_current_model()}


@router.post("/models/current")
async def set_current_model(name: str = None):
    """设置当前使用的模型 - 支持查询参数和JSON body"""
    # Import here to avoid circular import
    from ..config import Settings
    settings = Settings.from_env()
    
    # Try to get model name from query parameter first
    if name is None:
        # If not provided, try to get from runtime settings or use default
        name = settings.model
    
    if not name:
        raise HTTPException(status_code=400, detail="Model name is required")
    
    success = model_manager.set_current_model(name)
    if not success:
        raise HTTPException(status_code=400, detail=f"Failed to set model: {name}")
    return {"message": f"Current model set to '{name}'"}


@router.post("/models/pull")
async def pull_model(name: str):
    """拉取新模型"""
    try:
        result = await model_manager.pull_model(name)
        return {"message": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/models/{name}")
async def delete_model(name: str):
    """删除模型"""
    try:
        success = await model_manager.delete_model(name)
        if not success:
            raise HTTPException(status_code=404, detail="Model not found")
        return {"message": "Model deleted successfully"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/models/{name}")
async def get_model_details(name: str):
    """获取模型详情"""
    model = await model_manager.show_model(name)
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model