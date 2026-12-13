// build-app: test the docker-lister app, build its image and push it to Docker Hub.

pipeline {
    agent any

    options {
        buildDiscarder(logRotator(numToKeepStr: '10'))
        timeout(time: 15, unit: 'MINUTES')
    }

    environment {
        IMAGE = 'chevihome/docker-lister'
        // Same Python as the app image, so the tests run where the app runs.
        PYTHON_IMAGE = 'python:3.13-slim-trixie'
        TEST_CONTAINER = "build-app-test-${env.BUILD_NUMBER}"
        TEST_COMMAND = 'pip install -q --root-user-action=ignore -r requirements-dev.txt && ruff check . && ruff format --check . && pytest --cov'
    }

    stages {
        stage('Test') {
            steps {
                // Jenkins drives the host's Docker engine, which cannot see the
                // Jenkins workspace, so the code is copied into the test container.
                sh '''
                    docker create --name "$TEST_CONTAINER" --workdir /app "$PYTHON_IMAGE" sh -c "$TEST_COMMAND"
                    docker cp app/. "$TEST_CONTAINER:/app"
                    docker start --attach "$TEST_CONTAINER"
                '''
            }
        }

        stage('Build') {
            steps {
                sh 'docker build --tag "$IMAGE:$BUILD_NUMBER" --tag "$IMAGE:latest" ./app'
            }
        }

        stage('Push') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'dockerhub',
                    usernameVariable: 'DOCKERHUB_USER',
                    passwordVariable: 'DOCKERHUB_TOKEN'
                )]) {
                    sh 'echo "$DOCKERHUB_TOKEN" | docker login --username "$DOCKERHUB_USER" --password-stdin'
                }
                sh 'docker push "$IMAGE:$BUILD_NUMBER"'
                sh 'docker push "$IMAGE:latest"'
            }
        }
    }

    post {
        // Leave nothing behind on the Docker host: no test container, no images, no login.
        always {
            sh '''
                docker rm --force "$TEST_CONTAINER" > /dev/null 2>&1 || true
                docker rmi "$IMAGE:$BUILD_NUMBER" "$IMAGE:latest" > /dev/null 2>&1 || true
                docker logout
            '''
        }
    }
}
