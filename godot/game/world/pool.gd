class_name Pool
## Waiting for a task on the main thread.


## Some calls of a worker are answered by the rendering server, which works on the main thread. If that one only waits, both wait
## for ever; and Godot has as little as one thread for such tasks, so a worker of another job is enough. So: answer while waiting.
static func wait(task: int) -> void:
	while not WorkerThreadPool.is_task_completed(task):
		RenderingServer.force_sync()
		OS.delay_usec(50)
	WorkerThreadPool.wait_for_task_completion(task)
