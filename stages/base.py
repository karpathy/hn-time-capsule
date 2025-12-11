"""Abstract base interface for pipeline stages."""

from abc import ABC, abstractmethod


class PipelineStage(ABC):
    """Abstract base class for all pipeline stages.
    
    Each pipeline stage must implement:
    - name: A property returning the stage identifier
    - run(): The main execution method for the stage
    
    This interface allows for easy substitution of stage implementations
    and provides a consistent API across all stages.
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Return the stage name identifier.
        
        Returns:
            A string identifier for the stage (e.g., 'fetch', 'prompt')
        """
        pass
    
    @abstractmethod
    def run(self, target_date: str, **kwargs) -> None:
        """Execute the pipeline stage.
        
        Args:
            target_date: The target date in YYYY-MM-DD format
            **kwargs: Additional stage-specific arguments
        """
        pass
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name='{self.name}')>"
