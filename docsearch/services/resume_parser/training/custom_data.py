"""
简历解析训练数据集
生成IT行业简历的训练数据
"""

import json
import random
import logging
from typing import List, Dict, Any, Tuple, Optional
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("app")


# IT职位类别
IT_POSITIONS = {
    "后端开发": ["Python后端工程师", "Java后端工程师", "Go后端工程师", "Node.js工程师"],
    "前端开发": ["React前端工程师", "Vue前端工程师", "前端工程师", "Web前端开发"],
    "移动开发": ["iOS开发工程师", "Android开发工程师", "Flutter开发工程师", "React Native工程师"],
    "数据开发": ["大数据工程师", "数据工程师", "ETL工程师", "实时计算工程师"],
    "算法工程师": ["机器学习工程师", "深度学习工程师", "NLP算法工程师", "推荐算法工程师"],
    "运维开发": ["DevOps工程师", "SRE工程师", "运维开发工程师", "容器云工程师"],
    "测试开发": ["测试开发工程师", "自动化测试工程师", "性能测试工程师"],
    "嵌入式开发": ["嵌入式工程师", "驱动开发工程师", "物联网工程师"],
    "全栈开发": ["全栈工程师", "Python全栈", "JavaScript全栈"],
}

# 技术栈
SKILLS_DATABASE = {
    "后端": {
        "语言": ["Python", "Java", "Go", "C++", "Node.js", "PHP", "Ruby"],
        "框架": ["Django", "Flask", "FastAPI", "Spring Boot", "Spring Cloud", "Gin", "Echo", "Express"],
        "数据库": ["MySQL", "PostgreSQL", "MongoDB", "Redis", "Elasticsearch", "ClickHouse"],
        "中间件": ["Kafka", "RabbitMQ", "RocketMQ", "Pulsar", "Zookeeper"],
        "工具": ["Docker", "Kubernetes", "Jenkins", "Git", "Jira", "Confluence"],
    },
    "前端": {
        "语言": ["JavaScript", "TypeScript", "HTML", "CSS", "Sass", "Less"],
        "框架": ["React", "Vue", "Angular", "Next.js", "Nuxt.js", "Umi"],
        "状态管理": ["Redux", "MobX", "Vuex", "Pinia", "Zustand"],
        "构建工具": ["Webpack", "Vite", "Rollup", "Turbopack"],
        "UI库": ["Ant Design", "Element UI", "Material UI", "TailwindCSS"],
    },
    "移动端": {
        "iOS": ["Swift", "Objective-C", "SwiftUI", "UIKit", "Combine"],
        "Android": ["Kotlin", "Java", "Jetpack Compose", "Android SDK"],
        "跨平台": ["Flutter", "React Native", "Uni-app", "Weex"],
    },
    "数据": {
        "语言": ["Python", "Scala", "Java", "SQL"],
        "框架": ["Spark", "Flink", "Storm", "Hadoop", "Hive"],
        "数仓": ["Hive", "ClickHouse", "Doris", "StarRocks", "Snowflake"],
        "工具": ["Airflow", "DolphinScheduler", "DataX", "Fivetran"],
    },
    "算法": {
        "语言": ["Python", "C++"],
        "框架": ["TensorFlow", "PyTorch", "Scikit-learn", "XGBoost"],
        "领域": ["NLP", "CV", "推荐系统", "大模型", "强化学习"],
        "工具": ["CUDA", "ONNX", "TensorRT", "OpenCV"],
    },
}

# 城市列表
CITIES = ["北京", "上海", "深圳", "杭州", "广州", "成都", "武汉", "西安", "南京", "苏州"]

# 大学列表
UNIVERSITIES = {
    "985": ["清华大学", "北京大学", "浙江大学", "复旦大学", "上海交通大学", "南京大学", "中山大学", "武汉大学", "华中科技大学", "西安交通大学"],
    "211": ["北京邮电大学", "电子科技大学", "西安电子科技大学", "南京理工大学", "河海大学", "华东理工大学"],
    "普通": ["深圳大学", "杭州电子科技大学", "成都信息工程大学", "西安邮电大学"],
}

DEGREES = ["本科", "硕士", "博士"]
MAJORS = ["计算机科学与技术", "软件工程", "人工智能", "数据科学与大数据技术", "网络工程", "信息安全", "电子信息", "数学"]

# 公司名称
COMPANIES = [
    "阿里巴巴", "腾讯", "字节跳动", "百度", "美团", "京东", "网易", "小米", "华为",
    "滴滴出行", "快手", "拼多多", "蚂蚁金服", "商汤科技", "旷视科技", "依图科技",
    "携程", "58同城", "新浪", "搜狐", "360", "中兴通讯", "科大讯飞"
]

class ResumeDataGenerator:
    """简历数据生成器"""

    def __init__(self, random_seed: int = 42):
        random.seed(random_seed)

    def generate_synthetic_resume(self) -> Dict[str, Any]:
        """生成一份完整的IT简历数据"""

        # 随机选择职位方向
        position_category = random.choice(list(IT_POSITIONS.keys()))
        position = random.choice(IT_POSITIONS[position_category])

        # 基本信息
        first_names = ["伟", "芳", "娜", "敏", "静", "强", "磊", "洋", "勇", "军", "杰", "涛", "明", "超", "秀英"]
        last_names = ["王", "李", "张", "刘", "陈", "杨", "黄", "赵", "吴", "周", "徐", "孙", "马", "朱", "胡"]
        name = random.choice(last_names) + random.choice(first_names)

        age = random.randint(23, 40)
        work_years = max(0, age - 22 - random.randint(0, 4))
        phone = f"1{random.choice([3,5,7,8,9])}{random.randint(100000000, 999999999)}"

        email_providers = ["qq.com", "163.com", "gmail.com", "outlook.com", "foxmail.com"]
        email = f"{random.randint(10000, 99999)}@{random.choice(email_providers)}"

        city = random.choice(CITIES)

        # 教育背景
        university_type = random.choices(["985", "211", "普通"], weights=[0.3, 0.4, 0.3])[0]
        university = random.choice(UNIVERSITIES[university_type])
        degree = random.choice(DEGREES)
        major = random.choice(MAJORS)
        grad_year = random.randint(2015, 2024)

        # 工作经历
        work_experiences = []
        num_works = random.randint(1, 3)
        for _ in range(num_works):
            company = random.choice(COMPANIES)
            work_position = random.choice(IT_POSITIONS[position_category])
            duration = random.randint(1, 5)
            start_year = 2024 - sum(w["duration"] for w in work_experiences) - duration

            # 根据职位选择技能
            skills = self._get_skills_for_position(position_category)

            work_experiences.append({
                "company": company,
                "position": work_position,
                "duration": duration,
                "start_date": f"{start_year}.0{random.randint(1,12)}",
                "end_date": "至今" if random.random() > 0.7 else f"{start_year + duration}.0{random.randint(1,12)}",
                "description": self._generate_work_description(position_category),
                "skills_used": random.sample(skills, min(len(skills), random.randint(3, 6)))
            })

        # 专业技能
        all_skills = self._get_skills_for_position(position_category)
        personal_skills = random.sample(all_skills, min(len(all_skills), random.randint(5, 10)))

        # 项目经验
        projects = []
        num_projects = random.randint(1, 4)
        for _ in range(num_projects):
            project_names = [
                "电商推荐系统", "微服务架构改造", "实时数据分析平台", "智能客服系统",
                "移动端APP开发", "中台系统建设", "API网关", "监控告警系统",
                "用户画像系统", "风控系统", "支付系统", "订单系统"
            ]
            project_techs = personal_skills[:random.randint(2, 4)]
            projects.append({
                "name": random.choice(project_names),
                "role": random.choice(["负责人", "核心开发", "参与者"]),
                "duration": f"{random.randint(3, 12)}个月",
                "description": f"使用{', '.join(project_techs)}开发{random.choice(['高并发', '高可用', '分布式', '微服务'])}系统",
                "technologies": project_techs
            })

        # 其他信息
        salary_expectations = [f"{random.randint(15, 50)}k-{random.randint(20, 60)}k"]
        certificates = []
        if random.random() > 0.5:
            cert_options = ["AWS认证", "阿里云认证", "PMP", "CFA", "CPA", "软考高级", "OCP"]
            certificates = random.sample(cert_options, random.randint(1, 2))

        languages = []
        if random.random() > 0.3:
            languages = [{"language": "英语", "level": random.choice(["CET-4", "CET-6", "托福", "雅思"]) }]

        return {
            "basic_info": {
                "name": name,
                "phone": phone,
                "email": email,
                "city": city,
                "age": age,
                "work_years": work_years,
                "position": position
            },
            "education": {
                "school": university,
                "degree": degree,
                "major": major,
                "graduation_year": grad_year
            },
            "work_experiences": work_experiences,
            "skills": personal_skills,
            "projects": projects,
            "other": {
                "salary_expectation": salary_expectations[0] if salary_expectations else None,
                "certificates": certificates,
                "languages": languages
            }
        }

    def _get_skills_for_position(self, position_category: str) -> List[str]:
        """根据职位类别获取技能"""
        skills = []
        category_skills = SKILLS_DATABASE.get(position_category, {})
        for sub_category, skill_list in category_skills.items():
            skills.extend(skill_list)
        # 也添加一些通用技能
        skills.extend(["Git", "Linux", "Docker", "Agile", "Scrum"])
        return list(set(skills))

    def _generate_work_description(self, position_category: str) -> str:
        """生成工作描述"""
        templates = [
            f"负责{position_category}相关系统的设计和开发",
            f"参与{position_category}架构设计，优化系统性能",
            "带领团队完成多个项目的开发和上线",
            "负责代码审查和技术方案评审",
            "与产品、测试团队协作，保证项目按时交付",
            "持续优化系统性能，提升用户体验",
            "参与技术选型和架构设计",
        ]
        return "、".join(random.sample(templates, random.randint(2, 4)))

    def format_for_training(self, resume_data: Dict[str, Any]) -> str:
        """将简历数据格式化为训练文本"""

        # 构建简历文本
        lines = []

        # 基本信息
        basic = resume_data["basic_info"]
        lines.append(f"姓名: {basic['name']}")
        lines.append(f"电话: {basic['phone']}")
        lines.append(f"邮箱: {basic['email']}")
        lines.append(f"所在城市: {basic['city']}")
        lines.append(f"年龄: {basic['age']}")
        lines.append(f"工作年限: {basic['work_years']}年")
        lines.append("")

        # 教育背景
        edu = resume_data["education"]
        lines.append("教育背景")
        lines.append(f"{edu['school']} | {edu['degree']} | {edu['major']} | {edu['graduation_year']}年毕业")
        lines.append("")

        # 工作经历
        lines.append("工作经历")
        for work in resume_data["work_experiences"]:
            lines.append(f"{work['company']} | {work['position']} | {work['duration']}年")
            lines.append(f"时间: {work['start_date']} - {work['end_date']}")
            lines.append(f"职责: {work['description']}")
            lines.append("")

        # 专业技能
        lines.append("专业技能")
        skills_by_category = {}
        for skill in resume_data["skills"]:
            # 简单分类
            for cat, cat_skills in SKILLS_DATABASE.items():
                for sub_cat, sub_skills in cat_skills.items():
                    if skill in sub_skills:
                        skills_by_category.setdefault(sub_cat, []).append(skill)

        if skills_by_category:
            for cat, skills in skills_by_category.items():
                lines.append(f"{cat}: {', '.join(skills)}")
        else:
            lines.append(f"技术栈: {', '.join(resume_data['skills'][:5])}")
        lines.append("")

        # 项目经验
        lines.append("项目经验")
        for proj in resume_data["projects"]:
            lines.append(f"{proj['name']} | {proj['role']} | {proj['duration']}")
            lines.append(f"技术栈: {', '.join(proj['technologies'])}")
            lines.append(f"描述: {proj['description']}")
            lines.append("")

        return "\n".join(lines)

    def generate_training_pair(self) -> Tuple[str, str]:
        """生成训练对（输入文本，目标JSON）"""
        resume_data = self.generate_synthetic_resume()
        resume_text = self.format_for_training(resume_data)
        target_json = json.dumps(resume_data, ensure_ascii=False, indent=2)
        return resume_text, target_json


class CustomDataset:
    """简历解析训练数据集"""

    def __init__(self, mode: str = "train", num_samples: int = 100, save_dir: Optional[Path] = None):
        """
        初始化数据集

        Args:
            mode: train 或 validation
            num_samples: 生成样本数量
            save_dir: 数据集保存目录
        """
        self.mode = mode
        self.generator = ResumeDataGenerator(random_seed=42 if mode == "train" else 100)
        self.num_samples = num_samples
        self.data = self._generate_data()
        self.save_dir = save_dir

        # 保存数据集到文件
        if save_dir:
            self._save_to_file()

        logger.info(f"{mode}数据集生成完成，共{len(self.data)}条")

    def _generate_data(self) -> List[Dict[str, str]]:
        """生成训练数据"""
        data = []
        for _ in range(self.num_samples):
            resume_text, target_json = self.generator.generate_training_pair()
            data.append({
                "resume_text": resume_text,
                "target_json": target_json
            })
        return data

    def _save_to_file(self):
        """保存数据集到JSON文件"""
        if not self.save_dir:
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.mode}_dataset_{timestamp}.json"
        filepath = self.save_dir / filename

        # 保存数据集
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump({
                "mode": self.mode,
                "num_samples": self.num_samples,
                "timestamp": timestamp,
                "data": self.data
            }, f, indent=2, ensure_ascii=False)

        logger.info(f"{self.mode}数据集已保存到: {filepath}")

    def __len__(self):
        return len(self.data)

    def __getitem__(self, idx: int) -> Tuple[str, str]:
        """获取单个样本"""
        item = self.data[idx]
        return item["resume_text"], item["target_json"]


if __name__ == "__main__":
    # 测试数据生成
    generator = ResumeDataGenerator()
    resume_data = generator.generate_synthetic_resume()
    print("=== 生成的简历数据 ===")
    print(json.dumps(resume_data, ensure_ascii=False, indent=2))

    print("\n=== 格式化的简历文本 ===")
    resume_text = generator.format_for_training(resume_data)
    print(resume_text)
